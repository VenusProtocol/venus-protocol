// SPDX-License-Identifier: BSD-3-Clause
pragma solidity 0.8.25;

/// @notice ProtocolShareReserve as seen by a market. The real `updateAssetsState` only calls the Comptroller
///         (`isComptroller`), the pool registry (`getVTokenForAsset`) and the asset (`balanceOf`), and records its
///         own reserve totals; it never calls the market. Its own storage is never read by the specs, so it is left out.
contract ProtocolShareReserveModel {
    function updateAssetsState(address, address, uint8) external {}
}
