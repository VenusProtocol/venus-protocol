// SPDX-License-Identifier: BSD-3-Clause
pragma solidity 0.8.25;

import { PrimeV2 } from "../../../contracts/Tokens/Prime/PrimeV2.sol";

/// @notice PrimeV2 with getters for internal state. The getters only read storage.
contract PrimeV2Harness is PrimeV2 {
    constructor(
        address wrappedNativeToken,
        address nativeMarket,
        address xvsVault_,
        address xvsVaultRewardToken_,
        uint256 xvsVaultPoolId_,
        bool timeBased_,
        uint256 blocksPerYear_
    )
        PrimeV2(
            wrappedNativeToken,
            nativeMarket,
            xvsVault_,
            xvsVaultRewardToken_,
            xvsVaultPoolId_,
            timeBased_,
            blocksPerYear_
        )
    {}

    function marketExists(address m) external view returns (bool) {
        return markets[m].exists;
    }

    function marketRewardIndex(address m) external view returns (uint256) {
        return markets[m].rewardIndex;
    }

    function marketSupplyMultiplier(address m) external view returns (uint256) {
        return markets[m].supplyMultiplier;
    }

    function marketBorrowMultiplier(address m) external view returns (uint256) {
        return markets[m].borrowMultiplier;
    }

    function marketSumScore(address m) external view returns (uint256) {
        return markets[m].sumOfMembersScore;
    }

    function userScore(address m, address u) external view returns (uint256) {
        return interests[m][u].score;
    }

    function userAccrued(address m, address u) external view returns (uint256) {
        return interests[m][u].accrued;
    }

    function userLifetimeAccrued(address m, address u) external view returns (uint256) {
        return interests[m][u].lifetimeAccrued;
    }

    function userRewardIndex(address m, address u) external view returns (uint256) {
        return interests[m][u].rewardIndex;
    }

    function underlyingOf(address vToken) external view returns (address) {
        return _getUnderlying(vToken);
    }
}
