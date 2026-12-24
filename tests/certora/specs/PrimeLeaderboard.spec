/*
 * Step 12, PrimeLeaderboard: INV-29 (leaderboard side) and SP-44 (`xvsUpdated` only from the vault).
 *
 * INV-29 is split across two checks. XVSVault.spec (`primeToldOfStakeChange`) proves every change of a user's stake
 * in the Prime pool calls `xvsUpdated` for that user; this spec proves `xvsUpdated` sets `totalStaked` to the
 * vault's amount minus pending withdrawals, and that nothing else moves `totalStaked` once `stakersInitialized`.
 * Together: after any stake change, `totalStaked` equals the vault stake.
 *
 * Summaries: XVSVault `getUserInfo` reads ghosts per user; Prime's call back `accrueInterestAndUpdateScore(user)` is
 * NONDET (Prime does not call the leaderboard back; `xvsUpdated` is also nonReentrant).
 */

methods {
    function accessControlManager() external returns (address) envfree;
    function pendingOwner() external returns (address) envfree;
    function owner() external returns (address) envfree;
    function _.getUserInfo(address, uint256, address user) external => vaultInfoCVL(user) expect (uint256, uint256, uint256);
    function _.accrueInterestAndUpdateScore(address) external => NONDET;
    function _.isAllowedToCall(address caller, string) external => aclAllowedG(caller) expect bool;

    function totalStaked(address) external returns (uint256) envfree;
    function xvsVault() external returns (address) envfree;
    function stakersInitialized() external returns (bool) envfree;
    function getDepositCount(address) external returns (uint256) envfree;
}

persistent ghost aclAllowedG(address) returns bool;
persistent ghost vaultAmountG(address) returns uint256;
persistent ghost vaultPendingG(address) returns uint256;

function vaultInfoCVL(address user) returns (uint256, uint256, uint256) {
    uint256 rewardDebt;
    return (vaultAmountG(user), rewardDebt, vaultPendingG(user));
}

/// Sum of a user's deposit amounts, against `totalStaked`
ghost mapping(address => mathint) depositSumG {
    init_state axiom forall address u. depositSumG[u] == 0;
}
hook Sstore _depositStacks[KEY address u][INDEX uint256 i].amount uint128 v (uint128 prev) {
    depositSumG[u] = depositSumG[u] + v - prev;
}

/// INV-29 (leaderboard side): `xvsUpdated` sets `totalStaked` to the vault's amount minus pending withdrawals
rule xvsUpdatedSyncsStake(env e, address user) {
    xvsUpdated(e, user);
    assert to_mathint(totalStaked(user)) == vaultAmountG(user) - vaultPendingG(user);
}

rule xvsUpdatedSatisfy(env e, address user) {
    uint256 s0 = totalStaked(user);
    xvsUpdated(e, user);
    satisfy totalStaked(user) != s0;
}

/// The two seeding functions revert once `stakersInitialized` is set (proved by `seedingClosedAfterFinalize`), so
/// they have no successful run here and are left out.
definition isSeeding(method f) returns bool =
    f.selector == sig:initializeStakers(address[], uint256[], uint64[]).selector
    || f.selector == sig:finalizeInitialization().selector;

/// INV-29: once stakers are initialized, only `xvsUpdated` changes `totalStaked`
rule totalStakedChangesOnlyThroughVault(env e, method f, calldataarg args, address user) filtered { f -> !f.isView && !isSeeding(f) } {
    require stakersInitialized();
    uint256 s0 = totalStaked(user);
    f(e, args);
    assert totalStaked(user) != s0 => f.selector == sig:xvsUpdated(address).selector;
}

/// INV-29: once `stakersInitialized` is set, the seeding functions always revert
rule seedingClosedAfterFinalize(env e, method f, calldataarg args) filtered { f -> isSeeding(f) } {
    require stakersInitialized();
    f@withrevert(e, args);
    assert lastReverted;
}

rule seedingOpenSatisfy(env e) {
    require !stakersInitialized();
    finalizeInitialization(e);
    satisfy stakersInitialized();
}

/// SP-44: `xvsUpdated` accepts only the vault
rule xvsUpdatedOnlyVault(env e, address user) {
    address vault = xvsVault();
    xvsUpdated(e, user);
    assert e.msg.sender == vault;
}

/* ---------- admin functions ---------- */

definition isBoardAdmin(method f) returns bool =
    isSeeding(f) ||
    f.selector == sig:setMultiplierTiers(uint256[], uint256[]).selector ||
    f.selector == sig:setPrimeV2(address).selector ||
    f.selector == sig:setMaxLoopsLimit(uint256).selector;

/// Every leaderboard admin function needs the Access Control Manager
rule boardAdminRejectsUnauthorized(env e, method f, calldataarg args) filtered { f -> isBoardAdmin(f) } {
    f(e, args);
    assert aclAllowedG(e.msg.sender);
}

rule boardAdminSatisfy(env e, method f, calldataarg args) filtered { f -> isBoardAdmin(f) } {
    f@withrevert(e, args);
    satisfy !lastReverted;
}

definition isInitFn(method f) returns bool = f.selector == sig:initialize(address, uint256).selector;

/* ---------- owner and Access Control Manager address ---------- */

/// The owner, the pending owner and the Access Control Manager address change only through the owner, or through the
/// pending owner accepting. `initialize` is left out: it runs once on a fresh proxy.
rule boardOwnerRolesChangeOnlyByOwner(env e, method f, calldataarg args) filtered { f -> !f.isView && !isInitFn(f) } {
    address owner0 = owner();
    address pending0 = pendingOwner();
    address acm0 = accessControlManager();
    f(e, args);
    assert owner() != owner0 => e.msg.sender == owner0 || e.msg.sender == pending0;
    assert pendingOwner() != pending0 => e.msg.sender == owner0 || e.msg.sender == pending0;
    assert accessControlManager() != acm0 => e.msg.sender == owner0;
}

rule boardOwnerRolesChangeSatisfy(env e, address newOwner) {
    address pending0 = pendingOwner();
    transferOwnership(e, newOwner);
    satisfy pendingOwner() != pending0;
}
