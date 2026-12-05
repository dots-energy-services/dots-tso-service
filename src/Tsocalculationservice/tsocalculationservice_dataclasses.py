from dataclasses import dataclass
from typing import List

@dataclass
class AfrrEconomicDispatchOutput:
    x_up_ls_mw : List | None = None
    x_dn_ls_mw : List | None = None
    volume : List | None = None
    price : List | None = None
    node : List | None = None
    reserve_up : float | None = None
    reserve_down : float | None = None
    total_dispatch_cost : float | None = None

