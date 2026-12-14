// SPDX-License-Identifier: BSD-3-Clause
pragma solidity 0.8.25;

import { DiamondConsolidated } from "../../../contracts/Comptroller/Diamond/DiamondConsolidated.sol";
import { ComptrollerGetters } from "./ComptrollerGetters.sol";

/// @notice Every Comptroller facet in one contract, with no delegatecall, for the Certora specs.
contract ComptrollerHarness is DiamondConsolidated, ComptrollerGetters {}
