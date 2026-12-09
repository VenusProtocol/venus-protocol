// SPDX-License-Identifier: BSD-3-Clause
pragma solidity 0.8.25;

import { PrimeLiquidityProvider } from "../../../contracts/Tokens/Prime/PrimeLiquidityProvider.sol";

/// @notice PrimeLiquidityProvider with the clock read directly. `TimeManagerV8` reads it through an immutable
///         internal function pointer set in the constructor, which the Prover does not run, so every call through
///         it would revert. This returns what the constructor selects: the timestamp when time based, else the block.
contract PrimeLiquidityProviderHarness is PrimeLiquidityProvider {
    constructor(bool timeBased_, uint256 blocksPerYear_) PrimeLiquidityProvider(timeBased_, blocksPerYear_) {}

    function getBlockNumberOrTimestamp() public view override returns (uint256) {
        return isTimeBased ? block.timestamp : block.number;
    }
}
