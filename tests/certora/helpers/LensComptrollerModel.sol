// SPDX-License-Identifier: BSD-3-Clause
pragma solidity 0.8.25;

/// @notice The two Comptroller reads that return more than one word: an account's market list and the `markets`
///         tuple. ComptrollerLens and VAIController read them; every other Comptroller view is a ghost in the spec.
contract LensComptrollerModel {
    mapping(address => address[]) internal assetsOf;
    mapping(address => uint256) internal collateralFactorOf;

    function getAssetsIn(address account) external view returns (address[] memory) {
        return assetsOf[account];
    }

    function markets(address vToken) external view returns (bool, uint256, bool, uint256, uint256, uint96, bool) {
        return (true, collateralFactorOf[vToken], false, 0, 0, 0, false);
    }

    function assetsLength(address account) external view returns (uint256) {
        return assetsOf[account].length;
    }

    function assetAt(address account, uint256 i) external view returns (address) {
        return assetsOf[account][i];
    }

    function collateralFactor(address vToken) external view returns (uint256) {
        return collateralFactorOf[vToken];
    }
}
