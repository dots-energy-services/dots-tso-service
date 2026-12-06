from datetime import datetime
import unittest
from dots_infrastructure.DataClasses import SimulatorConfiguration
from esdl.esdl_handler import EnergySystemHandler
import helics as h
from dots_infrastructure import CalculationServiceHelperFunctions
from Tsocalculationservice.tsocalculationservice import Tsocalculationservice  
from dots_infrastructure.DataClasses import TimeStepInformation, SimulaitonDataPoint
import numpy as np

BROKER_TEST_PORT = 23404
START_DATE_TIME = datetime(2024, 1, 1, 0, 0, 0)
SIMULATION_DURATION_IN_SECONDS = 960
TEST_ID = "test-id"

def simulator_environment_e_connection():
    return SimulatorConfiguration("EConnection", [TEST_ID], "Mock-Econnection", "127.0.0.1", BROKER_TEST_PORT, "test-id", SIMULATION_DURATION_IN_SECONDS, START_DATE_TIME, "test-host", "test-port", "test-username", "test-password", "test-database-name", h.HelicsLogLevel.DEBUG, ["PVInstallation", "EConnection"])

class Test(unittest.TestCase):
    def setUp(self):
        CalculationServiceHelperFunctions.get_simulator_configuration_from_environment = simulator_environment_e_connection
        esh = EnergySystemHandler()
        esh.load_file("test.esdl")
        self.energy_system = esh.get_energy_system()

    def test_example(self):
        service = Tsocalculationservice()
        service.init_calculation_service(self.energy_system)
        flex_params = {'e_up': np.random.randint(0, 276, size=96), 'e_dn': np.random.randint(-276, 0, size=96), 'new_volume': 0.5, 'congestion_flag': False, 'new_price': 4.0, 'new_node': 131}
        # result = { 
        #         'x_up_ls_mw': [x*4/1000 for x in flex_params['e_up']], 
        #         'x_dn_ls_mw': [x*4/1000 for x in flex_params['e_dn']], 
        #         'volume': [0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], 
        #         'price': [25,30,20,40,35,5,10,15,-5,-10], 
        #         'node': [12,42,145,146,147,18,15,179,41,183],
        #         'reserve_up': 1.0, 
        #         'reserve_down': -4.0, 
        #         'total_dispatch_cost': np.float64(-193.84000000000003)}

        result_step = service.afrr_economic_dispatch(flex_params, 
                                                  datetime(2024,1,1),
                                                  TimeStepInformation(1,96), 
                                                  "test-id",None)

        print('--------MOL_step: ',result_step)
        # print('--------result: ',result)
        # Implement 
        # self.assertDictEqual(result, result_step) 
        dict_result = {}
        for i in range(3):
            dict_MOL_step_new = service.afrr_economic_dispatch(flex_params, 
                                                               datetime(2024,1,1),
                                                               TimeStepInformation(i,96),
                                                               "test-id",None)
            dict_result[i] = dict_MOL_step_new

        print('--------dict_result: ',dict_result)

if __name__ == '__main__':
    unittest.main()