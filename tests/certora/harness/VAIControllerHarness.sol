// SPDX-License-Identifier: BSD-3-Clause
pragma solidity 0.8.25;

import { VAIController } from "../../../contracts/Tokens/VAI/VAIController.sol";

/// @notice VAIController with getters for internal state. The getters only read storage.
contract VAIControllerHarness is VAIController {
    function accrualBlock() external view returns (uint256) {
        return accrualBlockNumber;
    }

    function storedMinterIndex(address minter) external view returns (uint256) {
        return vaiMinterInterestIndex[minter];
    }

    function notEntered() external view returns (bool) {
        return _notEntered;
    }
}
