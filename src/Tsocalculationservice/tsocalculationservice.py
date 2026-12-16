from datetime import datetime
from esdl import esdl
import helics as h
from dots_infrastructure.DataClasses import EsdlId, TimeStepInformation
from dots_infrastructure.CalculationServiceHelperFunctions import get_single_param_with_name, get_vector_param_with_name
from dots_infrastructure.Logger import LOGGER
from esdl import EnergySystem
from Tsocalculationservice.tsocalculationservice_base import TsocalculationserviceBase
from model.TSO import TSO
import pickle
import pyomo.environ as pyo
import time, psutil
from dots_infrastructure.Logger import LOGGER
import numpy as np
import json

class Tsocalculationservice(TsocalculationserviceBase):

    def init_calculation_service(self, energy_system: esdl.EnergySystem):
        LOGGER.info("init calculation service")
        # self.available_up = np.random.randint(0, 276, size=96)
        # self.available_down = np.random.randint(-276, 0, size=96)
        # self.congestion_flag = False
        # self.mol_update = json.dumps({'volume': [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], 
        #                    'price': [25,30,20,40,35,5,10,15,-5,-10],
        #                    'node': [12,42,145,146,147,18,15,179,41,183]})

        for esdl_id in self.simulator_configuration.esdl_ids:
            LOGGER.info(f"Example of iterating over esdl ids: {esdl_id}")

        self.tso = TSO()
        date = f'2023/05/01'
        self.nEV_group = 2

    def afrr_economic_dispatch(self, param_dict : dict, 
                               simulation_time : datetime, 
                               time_step_number : TimeStepInformation, 
                               esdl_id : EsdlId, 
                               energy_system : EnergySystem):
        
        tso = self.tso
        day_first = simulation_time
        print('---------day selected in TSO: ', day_first)
        self.tso.init_data(day_first)
        t = time_step_number.current_time_step_number - 1

        # Get data from BSP
        self.available_up = get_single_param_with_name(param_dict,"e_up")
        self.available_down = get_single_param_with_name(param_dict,"e_dn")
        self.available_up_mw = [x*4/1000*self.nEV_group for x in self.available_up]
        self.available_down_mw = [x*4/1000*self.nEV_group for x in self.available_down]

        print('----t, self.available_up, self.available_up_mw: ',t, self.available_up, self.available_up_mw)
        # get data from DSO
        # self.mol_update = get_single_param_with_name(param_dict, "mol_update")
        # self.new_price = get_single_param_with_name(param_dict, "new_price")
        # self.new_node= get_single_param_with_name(param_dict, "new_node")
        # self.congestion_flag = get_single_param_with_name(param_dict, "congestion_flag")
        result = tso.dispatch(t=t, available_up=self.available_up_mw, available_down=self.available_down_mw)
        mol_ = {'volume':result["volume"],
               'price': result["price"],
                'node': result["node"]}
        mol = {
            key: [x.item() if isinstance(x, np.generic) else x for x in values]
            for key, values in mol_.items()
        }
        
        print('--------TSO afrr_economic_dispatch: ',t, result)
        self.influx_connector.set_time_step_data_point(esdl_id, "available_up_mw", simulation_time, self.available_up_mw[-1])
        self.influx_connector.set_time_step_data_point(esdl_id, "available_dn_mw", simulation_time, self.available_down_mw[-1])
        self.influx_connector.set_time_step_data_point(esdl_id, "reserve_up", simulation_time, result["reserve_up"])
        self.influx_connector.set_time_step_data_point(esdl_id, "reserve_dn", simulation_time, result["reserve_down"])
        for j,val in enumerate(mol['node']):
            self.influx_connector.set_time_step_data_point(esdl_id, "mol_{}".format(val), simulation_time, mol['volume'][j])
        self.influx_connector.set_time_step_data_point(esdl_id, "total_cost", simulation_time, result["total_cost"])

        return {
            'x_up_ls_mw': self.available_up_mw,
            'x_dn_ls_mw': self.available_down_mw,
            'mol': json.dumps(mol),
            "reserve_up": result["reserve_up"],
            "reserve_down": result["reserve_down"],
            "total_dispatch_cost": result["total_cost"],
            }
    
if __name__ == "__main__":
    start_time = time.time()
    start_memory = psutil.virtual_memory().used
    start_cpu = psutil.cpu_percent(interval=1)

    helics_simulation_executor = Tsocalculationservice()
    helics_simulation_executor.start_simulation()
    helics_simulation_executor.stop_simulation()

    end_time = time.time()
    end_memory = psutil.virtual_memory().used
    end_cpu = psutil.cpu_percent(interval=1)

    # print('==> Total simulation time in MUSCLE 3: ', end_time-start_time)
    LOGGER.info(f"Runtime in DOTS-HELICS (TSO): {end_time - start_time:.4f} seconds")
    LOGGER.info(f"Memory usage: {(end_memory - start_memory) / (1024 ** 2):.2f} MB")
    LOGGER.info(f"CPU usage during run: {end_cpu:.2f}%")
