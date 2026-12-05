# TSO calculation service

This calculation service do the aFRR economic dispatch. It selects BSP bids based on the activated volume from TenneT website for the current interval and publishes the selected merit-order values for DSO validation.

## Calculation

| Calculation | Purpose | Inputs | Outputs |
|---|---|---|---|
| `afrr_economic_dispatch` | Dispatch up/down flexibility for the current interval against the TSO balancing requirements. | BSP availability `e_up`, `e_dn`; DSO bid updates `new_volume`, `new_loading`, `new_price`, `new_node`. | Flexibility limits `x_up_ls_mw`, `x_dn_ls_mw`; selected `volume`, `price`, `node`; `reserve_up`, `reserve_down`, `total_dispatch_cost`. |

The TSO's selected bid outputs form the merit order that DSO validates. BSP availability is converted from interval energy to power in the service adapter; keep the units in `input.json` and the DOTS scenario consistent.

## Data and configuration

TSO model parameters and balancing data are loaded by `src/model/TSO.py`. 