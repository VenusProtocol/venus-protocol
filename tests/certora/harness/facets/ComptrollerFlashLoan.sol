// SPDX-License-Identifier: BSD-3-Clause
pragma solidity 0.8.25;

import { MarketFacet } from "../../../../contracts/Comptroller/Diamond/facets/MarketFacet.sol";
import { SetterFacet } from "../../../../contracts/Comptroller/Diamond/facets/SetterFacet.sol";
import { PolicyFacet } from "../../../../contracts/Comptroller/Diamond/facets/PolicyFacet.sol";
import { FlashLoanFacet } from "../../../../contracts/Comptroller/Diamond/facets/FlashLoanFacet.sol";
import { ComptrollerGetters } from "../ComptrollerGetters.sol";

/// @notice Market, Setter, Policy and FlashLoan facets only: the whole Diamond in one contract runs the Prover out of memory. Same contract name as
///         ../ComptrollerHarness.sol so the specs run unchanged; a conf compiles one of these files.
contract ComptrollerHarness is MarketFacet, SetterFacet, PolicyFacet, FlashLoanFacet, ComptrollerGetters {}
