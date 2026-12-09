// SPDX-License-Identifier: BSD-3-Clause
pragma solidity 0.8.25;

import { MarketFacet } from "../../../contracts/Comptroller/Diamond/facets/MarketFacet.sol";
import { PoolMarketId } from "../../../contracts/Comptroller/Types/PoolMarketId.sol";
import { Action } from "../../../contracts/Comptroller/ComptrollerInterface.sol";

/// @notice Storage getters shared by the Comptroller harnesses. They only read storage.
abstract contract ComptrollerGetters is MarketFacet {
    function _market(uint96 poolId, address vToken) internal view returns (Market storage) {
        return _poolMarkets[getPoolMarketIndex(poolId, vToken)];
    }

    function marketListed(uint96 poolId, address vToken) external view returns (bool) {
        return _market(poolId, vToken).isListed;
    }

    function marketCF(uint96 poolId, address vToken) external view returns (uint256) {
        return _market(poolId, vToken).collateralFactorMantissa;
    }

    function marketLT(uint96 poolId, address vToken) external view returns (uint256) {
        return _market(poolId, vToken).liquidationThresholdMantissa;
    }

    function marketLI(uint96 poolId, address vToken) external view returns (uint256) {
        return _market(poolId, vToken).liquidationIncentiveMantissa;
    }

    function marketBorrowAllowed(uint96 poolId, address vToken) external view returns (bool) {
        return _market(poolId, vToken).isBorrowAllowed;
    }

    /// @dev Core pool membership (`accountMembership` is used for the Core pool only)
    function membership(address vToken, address account) external view returns (bool) {
        return _market(corePoolId, vToken).accountMembership[account];
    }

    function assetsLength(address account) external view returns (uint256) {
        return accountAssets[account].length;
    }

    function assetAt(address account, uint256 i) external view returns (address) {
        return address(accountAssets[account][i]);
    }

    function poolActive(uint96 poolId) external view returns (bool) {
        return pools[poolId].isActive;
    }

    function poolFallback(uint96 poolId) external view returns (bool) {
        return pools[poolId].allowCorePoolFallback;
    }

    function poolMarketsLength(uint96 poolId) external view returns (uint256) {
        return pools[poolId].vTokens.length;
    }

    function liquidationParams(uint96 poolId, address vToken) external view returns (uint256, uint256, uint256) {
        return getLiquidationParams(poolId, vToken);
    }

    function actionPausedFlag(address market, uint256 action) external view returns (bool) {
        return _actionPaused[market][action];
    }

    /// @dev Membership flag in a pool market entry (the code sets it only in Core pool entries)
    function poolMembership(uint96 poolId, address vToken, address account) external view returns (bool) {
        return _market(poolId, vToken).accountMembership[account];
    }

    /// @dev Wrappers that expose the internal checks (plan Step 7 item 6)
    function checkProtocolPause() external view {
        checkProtocolPauseState();
    }

    function checkActionPause(address market, uint8 action) external view {
        checkActionPauseState(market, Action(action));
    }

    function ensureListedMarket(uint96 poolId, address vToken) external view {
        ensureListed(_market(poolId, vToken));
    }

    /// @dev Reward state as plain values
    function supplyIndex(address vToken) external view returns (uint256) {
        return venusSupplyState[vToken].index;
    }

    function borrowIndexOf(address vToken) external view returns (uint256) {
        return venusBorrowState[vToken].index;
    }

    function supplyStateBlock(address vToken) external view returns (uint32) {
        return venusSupplyState[vToken].block;
    }
}
