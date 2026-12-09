/*
 * Step 12, PrimeLiquidityProvider item 5: accrual is at most the distribution speed times the blocks or seconds
 * elapsed and at most the balance held; only Prime receives released funds.
 * Token balances: a ghost per token and account; `transfer` moves exactly the amount.
 */

methods {
    function accessControlManager() external returns (address) envfree;
    function pendingOwner() external returns (address) envfree;
    function _.balanceOf(address a) external => tokenBalG[calledContract][a] expect uint256;
    function _.transfer(address to, uint256 amount) external => moveCVL(calledContract, to, amount) expect bool;
    function _.isAllowedToCall(address caller, string) external => aclAllowedG(caller) expect bool;

    function prime() external returns (address) envfree;
    function owner() external returns (address) envfree;
    function tokenAmountAccrued(address) external returns (uint256) envfree;
    function tokenDistributionSpeeds(address) external returns (uint256) envfree;
    function lastAccruedBlockOrSecond(address) external returns (uint256) envfree;
}

persistent ghost aclAllowedG(address) returns bool;
ghost mapping(address => mapping(address => uint256)) tokenBalG;
ghost mapping(address => mapping(address => mathint)) sentG;

function moveCVL(address token, address to, uint256 amount) returns bool {
    require tokenBalG[token][currentContract] >= amount;
    tokenBalG[token][currentContract] = assert_uint256(tokenBalG[token][currentContract] - amount);
    tokenBalG[token][to] = require_uint256(tokenBalG[token][to] + amount);
    sentG[token][to] = sentG[token][to] + amount;
    return true;
}

/// Item 5: one accrual adds at most speed x elapsed, and at most the balance not yet accrued
rule accrualBounded(env e, address token) {
    uint256 accrued0 = tokenAmountAccrued(token);
    uint256 last0 = lastAccruedBlockOrSecond(token);
    uint256 speed = tokenDistributionSpeeds(token);
    uint256 bal = tokenBalG[token][currentContract];
    // Safe: `lastAccruedBlockOrSecond` is only ever set to the current clock, and the clock never goes back
    require last0 <= getBlockNumberOrTimestamp(e);
    accrueTokens(e, token);
    uint256 now = lastAccruedBlockOrSecond(token);
    mathint added = tokenAmountAccrued(token) - accrued0;
    assert added <= (now - last0) * speed || now == last0 && added == 0;
    assert to_mathint(tokenAmountAccrued(token)) <= to_mathint(bal) || added == 0;
}

rule accrualSatisfy(env e, address token) {
    uint256 accrued0 = tokenAmountAccrued(token);
    accrueTokens(e, token);
    satisfy tokenAmountAccrued(token) > accrued0;
}

/// Item 5: tokens leave only to Prime (`releaseFunds`) or by the owner (`sweepToken`)
rule fundsGoOnlyToPrime(env e, method f, calldataarg args, address token, address to) filtered { f -> !f.isView } {
    address prime0 = prime();
    address owner0 = owner();
    require sentG[token][to] == 0;
    f(e, args);
    assert sentG[token][to] > 0 => to == prime0 || e.msg.sender == owner0;
}

rule releaseSatisfy(env e, address token) {
    address prime0 = prime();
    require sentG[token][prime0] == 0;
    releaseFunds(e, token);
    satisfy sentG[token][prime0] > 0;
}

/* ---------- admin functions ---------- */

definition isPlpAcl(method f) returns bool =
    f.selector == sig:pauseFundsTransfer().selector ||
    f.selector == sig:resumeFundsTransfer().selector ||
    f.selector == sig:setTokensDistributionSpeed(address[], uint256[]).selector ||
    f.selector == sig:setMaxTokensDistributionSpeed(address[], uint256[]).selector ||
    f.selector == sig:setMaxLoopsLimit(uint256).selector;

definition isPlpOwnerFn(method f) returns bool =
    f.selector == sig:initializeTokens(address[]).selector ||
    f.selector == sig:setPrimeToken(address).selector ||
    f.selector == sig:sweepToken(address, address, uint256).selector;

/// Each PLP admin function succeeds only for its gate: the Access Control Manager or the owner
rule plpAdminRejectsUnauthorized(env e, method f, calldataarg args) filtered { f -> isPlpAcl(f) || isPlpOwnerFn(f) } {
    address owner0 = owner();
    f(e, args);
    assert isPlpAcl(f) => aclAllowedG(e.msg.sender);
    assert isPlpOwnerFn(f) => e.msg.sender == owner0;
}

rule plpAdminSatisfy(env e, method f, calldataarg args) filtered { f -> isPlpAcl(f) || isPlpOwnerFn(f) } {
    f@withrevert(e, args);
    satisfy !lastReverted;
}

definition isInitFn(method f) returns bool =
    f.selector == sig:initialize(address, address[], uint256[], uint256[], uint256).selector;

/* ---------- owner and Access Control Manager address ---------- */

/// The owner, the pending owner and the Access Control Manager address change only through the owner, or through the
/// pending owner accepting. `initialize` is left out: it runs once on a fresh proxy.
rule plpOwnerRolesChangeOnlyByOwner(env e, method f, calldataarg args) filtered { f -> !f.isView && !isInitFn(f) } {
    address owner0 = owner();
    address pending0 = pendingOwner();
    address acm0 = accessControlManager();
    f(e, args);
    assert owner() != owner0 => e.msg.sender == owner0 || e.msg.sender == pending0;
    assert pendingOwner() != pending0 => e.msg.sender == owner0 || e.msg.sender == pending0;
    assert accessControlManager() != acm0 => e.msg.sender == owner0;
}

rule plpOwnerRolesChangeSatisfy(env e, address newOwner) {
    address pending0 = pendingOwner();
    transferOwnership(e, newOwner);
    satisfy pendingOwner() != pending0;
}
