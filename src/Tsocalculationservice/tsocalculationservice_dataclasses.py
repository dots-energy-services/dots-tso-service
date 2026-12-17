from dataclasses import dataclass
from typing import List

@dataclass
class AfrrEconomicDispatchOutput:
    x_up_ls_mw : List | None = None
    x_dn_ls_mw : List | None = None
    mol : str | None = None
    reserve_up : float | None = None
    reserve_down : float | None = None
    total_dispatch_cost : float | None = None

