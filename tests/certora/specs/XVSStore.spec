/*
 * Step 11 item 2: XVSStore pays only its owner (the vault). Its token balance leaves only through
 * `safeRewardTransfer` and `emergencyRewardWithdraw`, both owner only.
 */

methods {
    function owner() external returns (address) envfree;
    function admin() external returns (address) envfree;
    function pendingAdmin() external returns (address) envfree;
    function rewardTokens(address) external returns (bool) envfree;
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

/// The owner (the account paid by the store) changes only by the admin; the admin only by the pending admin; the pending
/// admin only by the admin or by its own accept; a reward token flag only by the admin or the owner
rule storeRolesChangeOnlyByRightCaller(env e, method f, calldataarg args, address token) filtered { f -> !f.isView } {
    address admin0 = admin();
    address pending0 = pendingAdmin();
    address owner0 = owner();
    bool reward0 = rewardTokens(token);
    f(e, args);
    assert owner() != owner0 => e.msg.sender == admin0;
    assert admin() != admin0 => e.msg.sender == pending0;
    assert pendingAdmin() != pending0 => e.msg.sender == admin0 || e.msg.sender == pending0;
    assert rewardTokens(token) != reward0 => e.msg.sender == admin0 || e.msg.sender == owner0;
}

rule storeRolesChangeSatisfy(env e, address newOwner) {
    address owner0 = owner();
    setNewOwner(e, newOwner);
    satisfy owner() != owner0;
}
