// SPDX-License-Identifier: BSD-3-Clause
pragma solidity 0.8.25;

/*
 * The five underlying token models from section 1 of the plan. A spec links one of them as the market's
 * underlying. Balances and allowances start symbolic, so the Prover checks every starting state.
 *
 * - ERC20Standard: returns true, moves the exact amount, reverts when the sender lacks balance or allowance.
 *   Fits all 54 live Core underlyings (mainnet fork test).
 * - ERC20ReturnsFalse: returns false instead of reverting.
 * - ERC20NoReturn: USDT style, returns nothing and reverts on failure.
 * - ERC20FeeOnTransfer: the receiver gets `amount - fee`, the sender pays `amount`. `fee` is any value up to amount.
 * - ERC20Blocklist: standard, but reverts when sender or receiver is blocked (bStock issuer blocklist, TUSD burn
 *   addresses).
 */

contract ERC20Standard {
    mapping(address => uint256) public balanceOf;
    mapping(address => mapping(address => uint256)) public allowance;
    uint256 public totalSupply;

    function transfer(address to, uint256 amount) external returns (bool) {
        _move(msg.sender, to, amount);
        return true;
    }

    function transferFrom(address from, address to, uint256 amount) external returns (bool) {
        _spend(from, amount);
        _move(from, to, amount);
        return true;
    }

    function approve(address spender, uint256 amount) external returns (bool) {
        allowance[msg.sender][spender] = amount;
        return true;
    }

    function _spend(address from, uint256 amount) internal {
        if (allowance[from][msg.sender] != type(uint256).max) {
            allowance[from][msg.sender] -= amount;
        }
    }

    function _move(address from, address to, uint256 amount) internal virtual {
        balanceOf[from] -= amount;
        balanceOf[to] += amount;
    }
}

contract ERC20ReturnsFalse {
    mapping(address => uint256) public balanceOf;
    mapping(address => mapping(address => uint256)) public allowance;
    uint256 public totalSupply;

    function transfer(address to, uint256 amount) external returns (bool) {
        if (balanceOf[msg.sender] < amount) return false;
        balanceOf[msg.sender] -= amount;
        balanceOf[to] += amount;
        return true;
    }

    function transferFrom(address from, address to, uint256 amount) external returns (bool) {
        if (balanceOf[from] < amount || allowance[from][msg.sender] < amount) return false;
        allowance[from][msg.sender] -= amount;
        balanceOf[from] -= amount;
        balanceOf[to] += amount;
        return true;
    }

    function approve(address spender, uint256 amount) external returns (bool) {
        allowance[msg.sender][spender] = amount;
        return true;
    }
}

contract ERC20NoReturn {
    mapping(address => uint256) public balanceOf;
    mapping(address => mapping(address => uint256)) public allowance;
    uint256 public totalSupply;

    function transfer(address to, uint256 amount) external {
        balanceOf[msg.sender] -= amount;
        balanceOf[to] += amount;
    }

    function transferFrom(address from, address to, uint256 amount) external {
        allowance[from][msg.sender] -= amount;
        balanceOf[from] -= amount;
        balanceOf[to] += amount;
    }

    function approve(address spender, uint256 amount) external {
        allowance[msg.sender][spender] = amount;
    }
}

contract ERC20FeeOnTransfer is ERC20Standard {
    /// @dev Fee taken on each transfer, capped at the amount; symbolic, so any fee is checked
    uint256 public fee;

    function _move(address from, address to, uint256 amount) internal override {
        uint256 charged = fee > amount ? amount : fee;
        balanceOf[from] -= amount;
        balanceOf[to] += amount - charged;
    }
}

contract ERC20Blocklist is ERC20Standard {
    mapping(address => bool) public blocked;

    function _move(address from, address to, uint256 amount) internal override {
        require(!blocked[from] && !blocked[to], "blocked");
        super._move(from, to, amount);
    }
}
