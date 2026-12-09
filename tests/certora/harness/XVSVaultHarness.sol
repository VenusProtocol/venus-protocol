// SPDX-License-Identifier: BSD-3-Clause
pragma solidity 0.5.16;
pragma experimental ABIEncoderV2;

import { XVSVault } from "../../../contracts/XVSVault/XVSVault.sol";

/// @notice XVSVault with getters for internal state. The getters only read storage.
contract XVSVaultHarness is XVSVault {
    function userAmount(address rt, uint256 pid, address u) external view returns (uint256) {
        return userInfos[rt][pid][u].amount;
    }

    function userPending(address rt, uint256 pid, address u) external view returns (uint256) {
        return userInfos[rt][pid][u].pendingWithdrawals;
    }

    function userRewardDebt(address rt, uint256 pid, address u) external view returns (uint256) {
        return userInfos[rt][pid][u].rewardDebt;
    }

    /// @dev Zero for a pool that does not exist, so it never reverts
    function poolToken(address rt, uint256 pid) external view returns (address) {
        if (pid >= poolInfos[rt].length) return address(0);
        return address(poolInfos[rt][pid].token);
    }

    function accRewardPerShareOf(address rt, uint256 pid) external view returns (uint256) {
        return poolInfos[rt][pid].accRewardPerShare;
    }

    function lastRewardOf(address rt, uint256 pid) external view returns (uint256) {
        return poolInfos[rt][pid].lastRewardBlockOrSecond;
    }

    function allocPointOf(address rt, uint256 pid) external view returns (uint256) {
        return poolInfos[rt][pid].allocPoint;
    }

    function requestsLength(address rt, uint256 pid, address u) external view returns (uint256) {
        return withdrawalRequests[rt][pid][u].length;
    }

    function requestLockedUntil(address rt, uint256 pid, address u, uint256 i) external view returns (uint256) {
        return withdrawalRequests[rt][pid][u][i].lockedUntil;
    }

    function nowBlockOrSecond() external view returns (uint256) {
        return getBlockNumberOrTimestamp();
    }
}
