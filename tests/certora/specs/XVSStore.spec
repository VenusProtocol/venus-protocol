/*
 * Step 11 item 2: XVSStore pays only its owner (the vault). Its token balance leaves only through
 * `safeRewardTransfer` and `emergencyRewardWithdraw`, both owner only.
 */

methods {
    function owner() external returns (address) envfree;
    function _.balanceOf(address a) external => storeBalG[calledContract][a] expect uint256;
    function _.transfer(address to, uint256 amount) external => storeMoveCVL(calledContract, to, amount) expect bool;
}

ghost mapping(address => mapping(address => uint256)) storeBalG;

function storeMoveCVL(address token, address to, uint256 amount) returns bool {
    require storeBalG[token][currentContract] >= amount;
    storeBalG[token][currentContract] = assert_uint256(storeBalG[token][currentContract] - amount);
    storeBalG[token][to] = require_uint256(storeBalG[token][to] + amount);
    return true;
}

rule storePaysOnlyForOwner(env e, method f, calldataarg args, address token) filtered { f -> !f.isView } {
    address owner0 = owner();
    uint256 bal0 = storeBalG[token][currentContract];
    f(e, args);
    assert storeBalG[token][currentContract] < bal0 => e.msg.sender == owner0;
}

rule storePaysSatisfy(env e, address token, address to, uint256 amount) {
    uint256 bal0 = storeBalG[token][currentContract];
    safeRewardTransfer(e, token, to, amount);
    satisfy storeBalG[token][currentContract] < bal0;
}
