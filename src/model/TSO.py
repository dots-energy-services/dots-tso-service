import oct2py
import matpower
import matplotlib.pyplot as plt

print(f"oct2py version: {oct2py.__version__}")
print(f"matpower version: {matpower.__version__}")

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from pyomo.environ import *
import pyomo.environ as pyo
from pathlib import Path
import pandas as pd

data_path = Path(__file__).resolve().parent / "input" / "data_combine_price_volume_power_loading_15p.csv"

class TSO:
    def __init__(self):
        """Initialize model state and configuration."""
        T_max = 96
        self.date = ''
        self.T_range = np.array([t for t in range(0, T_max)])
        self.flexibility_upward = pd.DataFrame({'id':[0,1,2,3,4],
                                        'name':['PV_house_G1','PV_house_G2','PV_house_G3','PV_house_G4','PV_house_G5'],
                                        'node':[12,42,145,146,147], 
                                        'type':['upward','upward','upward','upward','upward'],
                                        'gen_cost':[25,30,20,40,35]})

        self.flexibility_downward = pd.DataFrame({'id':[0,1,2,3,4],
                                            'name':['Bat_house_G1','Bat_house_G2','Bat_house_G3','Bat_house_G4','Bat_house_G5'],
                                            'node':[18,15,179,41,183], 
                                        'type':['downward','downward','downward','downward','downward'],
                                        'gen_cost':[5,10,15,-5,-10]})
        

        N = len(self.flexibility_upward)
        self.N = np.array([n for n in range(0, N)])
        M = len(self.flexibility_upward)
        self.M = np.array([n for n in range(0, M)])

        self.a_up = np.array(list(self.flexibility_upward['gen_cost']))
        self.a_down = np.array(list(self.flexibility_downward['gen_cost'])) 

        # Get up, down list from BSP/Aggregator
        self.x_up_ls_MW = []
        self.x_dn_ls_MW = [] 
        self.pmax = 0
        self.pmin = 0
        self.flag_dso_priority = 0 
        self.p2e = 4

    def init_data(self,date):
        """Init requirement data"""
        price_data = pd.read_csv(data_path, low_memory=False)
        price_data = price_data[:-96].drop(columns=['Unnamed: 0'])
        price_data['Date'] = pd.to_datetime(price_data['Date'])
        price_data['day_in_year'] = price_data['Date'].dt.dayofyear
        day_selected = list(price_data[price_data['Date']==date]['day_in_year'])[0]
        df_day_selected = price_data[price_data['day_in_year']==day_selected].reset_index()

        pr_up_new = df_day_selected['To regulate up']
        pr_dn_new = df_day_selected['To regulate down']
        pr_da_new = df_day_selected['DA_price']

        self.balance_price_sr_up = np.array(pr_up_new)
        self.balance_price_sr_down = np.array(pr_dn_new)

        # Regulate up and down (aFRR)
        regulate_up = list(df_day_selected['up_volume_MWh']) 
        regulate_sr_up = pd.Series(regulate_up)
        self.regulate_sr_up = np.array(regulate_sr_up)
        regulate_down =  [-x for x in list(df_day_selected['down_volume_MWh'])] 
        regulate_sr_down = pd.Series(regulate_down)
        self.regulate_sr_down = np.array(regulate_sr_down)
        self.imb_min_new = -max(self.regulate_sr_down) 
        self.imb_max_new = max(self.regulate_sr_up)

    def economic_dispatch(self,t):
        """Build and solve the economic_dispatch optimization model."""
        m = pyo.ConcreteModel()

        m.N = pyo.Set(initialize=self.N)
        m.M = pyo.Set(initialize=self.M)

        m.x_up = pyo.Var(m.N,  bounds = (0, self.pmax)) # MW
        m.x_down = pyo.Var(m.M,bounds = (self.pmin, 0))

        m.z_up = pyo.Var( bounds = (0, self.imb_max_new )) # MW
        m.z_down = pyo.Var( bounds = (self.imb_min_new, 0 ))

        m.u = pyo.Var(m.N, domain=pyo.Binary)
        m.v = pyo.Var(m.M, domain=pyo.Binary)

        # objective
        m.cost = pyo.Objective(expr = sum(m.x_up[n]*self.a_up[n]/self.p2e  for n in m.N) # device to p2e to convert from MW to MWh
                                        + sum(m.x_down[it]*self.a_down[it]/self.p2e  for it in m.M) # down_vol(-)*price(-): tennet pay (cost increase)/down_vol(-)*price(+): TSO get money (cost decrease) => +
                                        + m.z_up* self.balance_price_sr_up[t] 
                                        + m.z_down* self.balance_price_sr_down[t], sense=pyo.minimize) 
        
        m.add_up = pyo.Constraint(rule=lambda m: sum(m.x_up[n]/self.p2e for n in self.N)
                                                    + m.z_up == self.regulate_sr_up[t]) # MWh

        m.add_down = pyo.Constraint(rule=lambda m: sum(m.x_down[it]/self.p2e for it in self.M)
                                                    + m.z_down == - self.regulate_sr_down[t]) # MWh

        m.lb = pyo.Constraint(m.N, rule=lambda m, n: 0 <= m.x_up[n]) 
        m.ub = pyo.Constraint(m.N, rule=lambda m, n: self.x_up_ls_MW[t] >= m.x_up[n]) 
        m.lb_d = pyo.Constraint(m.M, rule=lambda m, n: 0 >= m.x_down[n])
        m.ub_d = pyo.Constraint(m.M, rule=lambda m, n: self.x_dn_ls_MW[t] <= m.x_down[n])
        return m

    def calculate_total_cost(self,m,t):
        """Calculate the TSO cost."""
        x_t = [m.x_up[n]() for n in m.N]
        x_t_down = [m.x_down[n]() for n in m.M]
        MOL_step = {'volume':x_t + x_t_down,'price':list(self.a_up)+list(self.a_down),
                    'type':list(self.flexibility_upward['type'])+list(self.flexibility_downward['type']),
                    'node':list(self.flexibility_upward['node'])+list(self.flexibility_downward['node']) }
        cost_t = sum(m.x_up[n] * self.a_up[n]/self.p2e + m.x_down[n] * self.a_down[n]/self.p2e for n in m.N)+m.z_up*self.balance_price_sr_up[t] + m.z_down*self.balance_price_sr_down[t]
        cost_t_DER = sum(m.x_up[n] * self.a_up[n]/self.p2e + m.x_down[n] * self.a_down[n]/self.p2e for n in m.N)
        total_cost_step = pyo.value(cost_t)
        total_cost_step_from_der = pyo.value(cost_t_DER)
        cost_origin = self.regulate_sr_up[t]*self.balance_price_sr_up[t]+(-self.regulate_sr_down[t])*self.balance_price_sr_down[t]
        return MOL_step,total_cost_step, total_cost_step_from_der

    def get_MOL_step_updated(self,t):
        """Solve the economic dispatch and return the MOL."""
        m_disp = self.economic_dispatch(t)
        pyo.SolverFactory('gurobi_direct', manage_env=False).solve(m_disp) 
        MOL,total_cost_step,total_cost_step_from_der = self.calculate_total_cost(m_disp,t)
        return m_disp, MOL, total_cost_step,total_cost_step_from_der

    def draw_graph(self,MOL,flag='UP'):
        if flag == 'UP':
            fig, ax = plt.subplots(max(self.N)+1, 1, figsize=(8, 1.5*max(self.N)+1))
            for n in self.N:
                value1 = [MOL[t]['volume'][n] for t in self.T_range]
                ax[n].bar(self.T_range+1, value1,label='DERs flexibility' )
                ax[n].set_xlim(0, max(self.T_range)+2)
                ax[n].plot(self.T_range+1, self.x_up_ls_MW, 'r--')
                if n == self.N[-1]:
                    ax[n].set_xlabel('PTU')
                ax[n].set_ylabel(f'Unit {str(n+1)} (MWh)')
        else:
            fig, ax = plt.subplots(max(self.M)+1, 1, figsize=(8, 1.5*max(self.M)+1))
            for n in self.M:
                value1 = [MOL[t]['volume'][n+len(self.N)] for t in self.T_range]
                ax[n].bar(self.T_range+1, value1,label='DERs flexibility')
                ax[n].set_xlim(0, max(self.T_range)+2)
                ax[n].plot(self.T_range+1, self.x_dn_ls_MW, 'r--')
                if n == self.M[-1]:
                    ax[n].set_xlabel('PTU')
                ax[n].set_ylabel(f'Unit {str(n+1)} (MWh)')

        fig.tight_layout()
        plt.show()

    def dispatch(self,t,available_up,available_down):
        self.x_up_ls_MW = available_up
        self.x_dn_ls_MW = available_down
        m, MOL, total_cost_step,total_cost_step_from_der = self.get_MOL_step_updated(t)
        accepted_up = [m.x_up[n]() for n in m.N]
        accepted_down = [m.x_down[n]() for n in m.M]

        residual_up = pyo.value(m.z_up)
        residual_down = pyo.value(m.z_down)

        residual_up = pyo.value(m.z_up)
        residual_down = pyo.value(m.z_down)

        return {
            "reserve_up": residual_up,
            "reserve_down": residual_down,
            "total_cost": total_cost_step,
            "der_cost": total_cost_step_from_der,
            'volume': MOL['volume'],
            'price': MOL['price'],
            'node': MOL['node']
        }
