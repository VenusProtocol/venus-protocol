/*
 * Step 11: XVS staking (XVSVault, Solidity 0.5.16).
 *
 * Summaries and why each is safe:
 * - Staked tokens: a ghost balance per token and account. `transferFrom` and `transfer` move exactly the amount
 *   (the plan's standard ERC20 assumption for INV-28); a transfer larger than the balance is not modelled, since the
 *   real token reverts and so does the whole call.
 * - XVSStore `safeRewardTransfer`: records the amount sent per token and user, capped by the store's balance as the
 *   real store caps it; `setRewardToken`: NONDET. The store pays rewards from its own balance, never the vault's
 *   (checked in XVSStore.spec).
 * - Prime `xvsUpdated`: records the user it was called for; it cannot call back (the vault is nonReentrant).
 * - Access Control Manager: an arbitrary yes or no per caller.
 * Assumption for SP-46 (plan): the only pool staking XVS is pool 0 under reward token `xvsAddress`, as on mainnet.
 */

methods {
    function _.balanceOf(address a) external => tokenBalG[calledContract][a] expect uint256;
    function _.transfer(address to, uint256 amount) external => moveCVL(calledContract, currentContract, to, amount) expect bool;
    function _.transferFrom(address from, address to, uint256 amount) external => moveCVL(calledContract, from, to, amount) expect bool;
    function _.safeRewardTransfer(address token, address to, uint256 amount) external => recordRewardPaid(calledContract, token, to, amount) expect void;
    function _.setRewardToken(address, bool) external => NONDET;
    function _.rewardTokens(address) external => NONDET;
    function _.xvsUpdated(address u) external => recordXvsUpdated(u) expect void;
    function _.isAllowedToCall(address caller, string) external => aclAllowedG(caller) expect bool;
    // Same check one level up: the Prover could not resolve the ACM call in `add`, `setRewardAmountPerBlockOrSecond`
    // and `setWithdrawalLockingPeriod` (pointer analysis failed on the signature string), so the result was unconstrained
    function AccessControlledV5._checkAccessAllowed(string memory) internal with (env e) => aclCheckCVL(e.msg.sender);
    function _.admin() external => NONDET;
    // Safe: the vault's callees (tokens, XVSStore, Prime, ACM) never call back into the vault (nonReentrant) and
    // keep no state the spec reads; summarized calls above are unaffected
    unresolved external in _._ => DISPATCH [] default NONDET;
    function _._acceptImplementation() external => NONDET;

    function admin() external returns (address) envfree;
    function xvsAddress() external returns (address) envfree;
    function primeRewardToken() external returns (address) envfree;
    function primePoolId() external returns (uint256) envfree;
    function delegates(address) external returns (address) envfree;
    function nonces(address) external returns (uint256) envfree;
    function vaultPaused() external returns (bool) envfree;
    function getCurrentVotes(address) external returns (uint96) envfree;
    function totalPendingWithdrawals(address, uint256) external returns (uint256) envfree;
    function totalAllocPoints(address) external returns (uint256) envfree;
    function rewardTokenAmountsPerBlockOrSecond(address) external returns (uint256) envfree;
    function userAmount(address, uint256, address) external returns (uint256) envfree;
    function userPending(address, uint256, address) external returns (uint256) envfree;
    function userRewardDebt(address, uint256, address) external returns (uint256) envfree;
    function pendingRewardTransfers(address, address) external returns (uint256) envfree;
    function poolToken(address, uint256) external returns (address) envfree;
    function poolLength(address) external returns (uint256) envfree;
    function accRewardPerShareOf(address, uint256) external returns (uint256) envfree;
    function lastRewardOf(address, uint256) external returns (uint256) envfree;
    function allocPointOf(address, uint256) external returns (uint256) envfree;
    function requestsLength(address, uint256, address) external returns (uint256) envfree;
    function requestLockedUntil(address, uint256, address, uint256) external returns (uint256) envfree;
}

persistent ghost aclAllowedG(address) returns bool;

/// `_checkAccessAllowed`: reverts unless the ACM allows the caller (the string is not modelled, as for `isAllowedToCall`; `scripts/check_acl_strings.py` checks it)
function aclCheckCVL(address caller) {
    if (!aclAllowedG(caller)) {
        revert("access denied");
    }
}

ghost mapping(address => mapping(address => uint256)) tokenBalG;

function moveCVL(address token, address from, address to, uint256 amount) returns bool {
    require tokenBalG[token][from] >= amount;
    tokenBalG[token][from] = assert_uint256(tokenBalG[token][from] - amount);
    tokenBalG[token][to] = require_uint256(tokenBalG[token][to] + amount);
    return true;
}

/// Reward the store sent per reward token and user
ghost mapping(address => mapping(address => mathint)) rewardPaidG;

/// The store pays at most its own balance (`XVSStore.safeRewardTransfer`), so a request above it is not counted in full
function recordRewardPaid(address store, address token, address to, uint256 amount) {
    uint256 bal = tokenBalG[token][store];
    rewardPaidG[token][to] = rewardPaidG[token][to] + (amount > bal ? bal : amount);
}

ghost mapping(address => bool) xvsUpdatedFor;
/// The user's Prime pool stake at the last `xvsUpdated` call for them, so a rule can check Prime read the new stake
ghost mapping(address => mathint) stakeAtUpdateG;

function recordXvsUpdated(address u) {
    xvsUpdatedFor[u] = true;
    address rt = primeRewardToken();
    uint256 pid = primePoolId();
    stakeAtUpdateG[u] = userAmount(rt, pid, u) - userPending(rt, pid, u);
}

/* ---------- ghost sums and mirrors ---------- */

/// Sum of all users' `amount` per pool
ghost mapping(address => mapping(uint256 => mathint)) sumAmountG {
    init_state axiom forall address rt. forall uint256 pid. sumAmountG[rt][pid] == 0;
}

/// XVS pool (pool 0 under `xvsAddress`) amount and pending per user, mirrored from storage; the stake is their
/// difference. The vote sum per delegate, and the delegate per user
ghost mapping(address => uint256) xAmtG {
    init_state axiom forall address u. xAmtG[u] == 0;
}
ghost mapping(address => uint256) xPendG {
    init_state axiom forall address u. xPendG[u] == 0;
}
definition stakeOf(address u) returns mathint = xAmtG[u] - xPendG[u];
ghost mapping(address => mathint) voteSumG {
    init_state axiom forall address d. voteSumG[d] == 0;
}
ghost mapping(address => address) delegG {
    init_state axiom forall address u. delegG[u] == 0;
}
persistent ghost address xvsG;

hook Sload address v xvsAddress {
    require xvsG == v;
}
hook Sstore xvsAddress address v {
    xvsG = v;
}

hook Sstore userInfos[KEY address rt][KEY uint256 pid][KEY address u].amount uint256 v (uint256 prev) {
    sumAmountG[rt][pid] = sumAmountG[rt][pid] + v - prev;
    if (rt == xvsG && pid == 0) {
        xAmtG[u] = v;
        voteSumG[delegG[u]] = voteSumG[delegG[u]] + v - prev;
    }
}
hook Sload uint256 v userInfos[KEY address rt][KEY uint256 pid][KEY address u].amount {
    if (rt == xvsG && pid == 0) { require xAmtG[u] == v; }
}
hook Sstore userInfos[KEY address rt][KEY uint256 pid][KEY address u].pendingWithdrawals uint256 v (uint256 prev) {
    if (rt == xvsG && pid == 0) {
        xPendG[u] = v;
        voteSumG[delegG[u]] = voteSumG[delegG[u]] - v + prev;
    }
}
hook Sload uint256 v userInfos[KEY address rt][KEY uint256 pid][KEY address u].pendingWithdrawals {
    if (rt == xvsG && pid == 0) { require xPendG[u] == v; }
}
/// Safe: a new checkpoint needs a new block or second (`_writeCheckpoint`), so 2^32 - 1 checkpoints for one delegate
/// take over 136 years of seconds; below that the uint32 `nCheckpoints + 1` (Solidity 0.5, unchecked) cannot wrap
hook Sload uint32 v numCheckpoints[KEY address d] {
    require v < max_uint32;
}
hook Sload address v delegates[KEY address u] {
    require delegG[u] == v;
}
hook Sstore delegates[KEY address u] address v (address prev) {
    voteSumG[prev] = voteSumG[prev] - stakeOf(u);
    voteSumG[v] = voteSumG[v] + stakeOf(u);
    delegG[u] = v;
}

/// Withdrawal queue mirror: length and `lockedUntil` per entry
ghost mapping(address => mapping(uint256 => mapping(address => uint256))) reqLenG {
    init_state axiom forall address rt. forall uint256 pid. forall address u. reqLenG[rt][pid][u] == 0;
}
ghost mapping(address => mapping(uint256 => mapping(address => mapping(uint256 => uint128)))) reqLockG;

hook Sload uint256 v withdrawalRequests[KEY address rt][KEY uint256 pid][KEY address u].length {
    require reqLenG[rt][pid][u] == v;
}
hook Sstore withdrawalRequests[KEY address rt][KEY uint256 pid][KEY address u].length uint256 v {
    reqLenG[rt][pid][u] = v;
}
hook Sload uint128 v withdrawalRequests[KEY address rt][KEY uint256 pid][KEY address u][INDEX uint256 i].lockedUntil {
    require reqLockG[rt][pid][u][i] == v;
}
hook Sstore withdrawalRequests[KEY address rt][KEY uint256 pid][KEY address u][INDEX uint256 i].lockedUntil uint128 v {
    reqLockG[rt][pid][u][i] = v;
}

definition isUserAction(method f) returns bool =
    f.selector == sig:deposit(address, uint256, uint256).selector ||
    f.selector == sig:requestWithdrawal(address, uint256, uint256).selector ||
    f.selector == sig:executeWithdrawal(address, uint256).selector ||
    f.selector == sig:claim(address, address, uint256).selector ||
    f.selector == sig:delegate(address).selector ||
    f.selector == sig:delegateBySig(address, uint256, uint256, uint8, bytes32, bytes32).selector;

/* ---------- INV-28 ---------- */

/// INV-28, first part: pending withdrawals never exceed the stake
invariant pendingAtMostAmount(address rt, uint256 pid, address u)
    userPending(rt, pid, u) <= userAmount(rt, pid, u);

/// Every listed pool has a nonzero staked token (`add` rejects the zero address and nothing else writes `token`)
invariant listedPoolHasToken(address rt, uint256 pid)
    pid < poolLength(rt) => poolToken(rt, pid) != 0;

/// Vacuity: `add` lists a new pool
rule listedPoolSatisfy(env e, address rt, uint256 alloc, address token, uint256 rate, uint256 lock) {
    uint256 len0 = poolLength(rt);
    add(e, rt, alloc, token, rate, lock);
    satisfy poolLength(rt) > len0;
}

/// INV-28, second part: the users' amounts in a pool are covered by the vault's balance of its staked token
invariant amountsCoveredByBalance(address rt, uint256 pid)
    sumAmountG[rt][pid] <= to_mathint(tokenBalG[poolToken(rt, pid)][currentContract]) &&
    (poolToken(rt, pid) == 0 => sumAmountG[rt][pid] == 0)
    {
        // Plan assumption: no two pools share a staked token (`add` enforces it through `isStakedToken`), and the
        // vault never calls itself
        preserved deposit(address rt2, uint256 pid2, uint256 amount) with (env e) {
            require (rt2 == rt && pid2 == pid) || poolToken(rt2, pid2) != poolToken(rt, pid);
            require e.msg.sender != currentContract;
            requireInvariant listedPoolHasToken(rt2, pid2);
        }
        preserved executeWithdrawal(address rt2, uint256 pid2) with (env e) {
            require (rt2 == rt && pid2 == pid) || poolToken(rt2, pid2) != poolToken(rt, pid);
            requireInvariant listedPoolHasToken(rt2, pid2);
            requireInvariant pendingAtMostAmount(rt2, pid2, e.msg.sender);
            require e.msg.sender != currentContract;
        }
        preserved add(address rt2, uint256 alloc, address token, uint256 rate, uint256 lock) with (env e) {
            require token != poolToken(rt, pid) || poolToken(rt, pid) == 0;
        }
        preserved with (env e) {
            require e.msg.sender != currentContract;
        }
    }

rule depositSatisfy(env e, address rt, uint256 pid, uint256 amount) {
    deposit(e, rt, pid, amount);
    satisfy amount > 0;
}

/* ---------- SP-45 ---------- */

/// SP-45: the withdrawal queue is ordered with the earliest unlock time last
invariant requestQueueOrdered(address rt, uint256 pid, address u)
    forall uint256 i. forall uint256 j. (j == i + 1 && j < reqLenG[rt][pid][u]) => reqLockG[rt][pid][u][i] >= reqLockG[rt][pid][u][j];

/// SP-45: a request cannot exceed the stake minus what is already pending
rule requestAtMostFreeStake(env e, address rt, uint256 pid, uint256 amount) {
    uint256 a0 = userAmount(rt, pid, e.msg.sender);
    uint256 p0 = userPending(rt, pid, e.msg.sender);
    requestWithdrawal(e, rt, pid, amount);
    assert to_mathint(a0) >= p0 + amount;
    assert to_mathint(userPending(rt, pid, e.msg.sender)) == p0 + amount;
}

/// SP-45: a withdrawal pays exactly the requests it removes, all of them unlocked, and leaves no unlocked request
/// at the head of the queue
rule withdrawalPaysUnlockedExactly(env e, address rt, uint256 pid, uint256 k) {
    address token = poolToken(rt, pid);
    address user = e.msg.sender;
    require user != currentContract;
    requireInvariant requestQueueOrdered(rt, pid, user);
    uint256 p0 = userPending(rt, pid, user);
    uint256 bal0 = tokenBalG[token][user];
    uint256 len0 = requestsLength(rt, pid, user);
    // Any index: if request `k` is removed by the call, it was unlocked
    mathint lockK = k < len0 ? to_mathint(requestLockedUntil(rt, pid, user, k)) : 0;
    executeWithdrawal(e, rt, pid);
    uint256 len = requestsLength(rt, pid, user);
    mathint paid = tokenBalG[token][user] - bal0;
    assert paid == p0 - userPending(rt, pid, user);
    assert len > 0 => to_mathint(requestLockedUntil(rt, pid, user, assert_uint256(len - 1))) > to_mathint(e.block.timestamp);
    assert k >= len && k < len0 => lockK <= to_mathint(e.block.timestamp);
}

rule withdrawalSatisfy(env e, address rt, uint256 pid) {
    executeWithdrawal(e, rt, pid);
    satisfy true;
}

/// SP-45 (reward part, Certora side): a pool update raises the reward per share by the pool's share of the
/// emission over the elapsed blocks or seconds, divided by the balance minus pending withdrawals (rounded down)
rule poolUpdateAddsShareOfEmission(env e, address rt, uint256 pid) {
    address token = poolToken(rt, pid);
    uint256 acc0 = accRewardPerShareOf(rt, pid);
    uint256 last0 = lastRewardOf(rt, pid);
    mathint supply = tokenBalG[token][currentContract] - totalPendingWithdrawals(rt, pid);
    uint256 rate = rewardTokenAmountsPerBlockOrSecond(rt);
    uint256 alloc = allocPointOf(rt, pid);
    uint256 total = totalAllocPoints(rt);
    updatePool(e, rt, pid);
    uint256 now = lastRewardOf(rt, pid);
    mathint reward = now > last0 && supply > 0 ? ((now - last0) * rate * alloc) / total : 0;
    assert supply > 0 => to_mathint(accRewardPerShareOf(rt, pid)) == acc0 + (reward * 10^12) / supply;
    assert supply <= 0 => accRewardPerShareOf(rt, pid) == acc0;
}

/// SP-45 (reward part, user level): a claim credits the user, paid now or owed for later, exactly the reward on
/// their stake minus pending withdrawals since their last reward debt, and resets the debt to that stake's total
rule claimPaysRewardOnStakeOnly(env e, address acct, address rt, uint256 pid) {
    require rewardPaidG[rt][acct] == 0;
    uint256 owed0 = pendingRewardTransfers(rt, acct);
    uint256 debt0 = userRewardDebt(rt, pid, acct);
    claim(e, acct, rt, pid);
    uint256 amt = userAmount(rt, pid, acct);
    uint256 pend = userPending(rt, pid, acct);
    mathint total = ((amt - pend) * accRewardPerShareOf(rt, pid)) / 10^12;
    mathint earned = amt > 0 ? total - debt0 : 0;
    mathint credited = rewardPaidG[rt][acct] + pendingRewardTransfers(rt, acct) - owed0;
    assert credited == earned;
    assert earned > 0 => to_mathint(userRewardDebt(rt, pid, acct)) == total;
}

rule claimPaysSatisfy(env e, address acct, address rt, uint256 pid) {
    require rewardPaidG[rt][acct] == 0;
    claim(e, acct, rt, pid);
    satisfy rewardPaidG[rt][acct] > 0;
}

rule poolUpdateSatisfy(env e, address rt, uint256 pid) {
    uint256 acc0 = accRewardPerShareOf(rt, pid);
    updatePool(e, rt, pid);
    satisfy accRewardPerShareOf(rt, pid) > acc0;
}

/* ---------- SP-46 ---------- */

/// SP-46: a delegate's current votes equal the summed XVS stake of the users delegating to them
invariant votesMatchDelegatedStake(address d)
    d != 0 => to_mathint(getCurrentVotes(d)) == voteSumG[d]
    {
        // Plan assumption: only pool 0 under `xvsAddress` stakes XVS
        preserved deposit(address rt, uint256 pid, uint256 amount) with (env e) {
            require poolToken(rt, pid) == xvsAddress() <=> (rt == xvsAddress() && pid == 0);
        }
        preserved requestWithdrawal(address rt, uint256 pid, uint256 amount) with (env e) {
            require poolToken(rt, pid) == xvsAddress() <=> (rt == xvsAddress() && pid == 0);
        }
        preserved executeWithdrawal(address rt, uint256 pid) with (env e) {
            require poolToken(rt, pid) == xvsAddress() <=> (rt == xvsAddress() && pid == 0);
            requireInvariant pendingAtMostAmount(rt, pid, e.msg.sender);
        }
        preserved with (env e) {
            require poolToken(xvsAddress(), 0) == xvsAddress();
        }
    }

/// SP-46: a signature with a used nonce or past its expiry is rejected
rule delegateBySigRejectsReplayAndExpiry(env e, address d, uint256 nonce, uint256 expiry, uint8 v, bytes32 r, bytes32 s) {
    delegateBySig(e, d, nonce, expiry, v, r, s);
    assert e.block.timestamp <= expiry;
    delegateBySig@withrevert(e, d, nonce, expiry, v, r, s);
    assert lastReverted;
}

rule delegateBySigSatisfy(env e, address d, uint256 nonce, uint256 expiry, uint8 v, bytes32 r, bytes32 s) {
    delegateBySig(e, d, nonce, expiry, v, r, s);
    satisfy d != 0;
}

/// SP-46: a user's action changes only that user's stake and pending amount, and only the votes of their old and
/// new delegate
rule userActionTouchesOnlyOwnStake(env e, method f, calldataarg args, address other, address rt, uint256 pid, address d)
    filtered { f -> isUserAction(f) && f.selector != sig:delegateBySig(address, uint256, uint256, uint8, bytes32, bytes32).selector }
{
    require other != e.msg.sender;
    address oldDelegate = delegates(e.msg.sender);
    uint256 a0 = userAmount(rt, pid, other);
    uint256 p0 = userPending(rt, pid, other);
    uint96 votes0 = getCurrentVotes(d);
    f(e, args);
    assert userAmount(rt, pid, other) == a0 && userPending(rt, pid, other) == p0;
    assert getCurrentVotes(d) != votes0 => d == oldDelegate || d == delegates(e.msg.sender);
}

/* ---------- item 4: Prime is told about every stake change ---------- */

/// Item 4: every change of a user's stake in the Prime pool calls `primeToken.xvsUpdated` for that user
rule primeToldOfStakeChange(env e, method f, calldataarg args, address u) filtered { f -> !f.isView } {
    address rt = primeRewardToken();
    uint256 pid = primePoolId();
    require !xvsUpdatedFor[u];
    mathint stake0 = userAmount(rt, pid, u) - userPending(rt, pid, u);
    f(e, args);
    mathint stake1 = userAmount(rt, pid, u) - userPending(rt, pid, u);
    assert stake1 != stake0 => xvsUpdatedFor[u];
}

/// Item 4, order: the last `xvsUpdated` call for the user comes after the stake write, so Prime (and the leaderboard,
/// which reads the vault in that call) sees the new stake, not the old one
rule primeToldAfterStakeWrite(env e, method f, calldataarg args, address u) filtered { f -> !f.isView } {
    address rt = primeRewardToken();
    uint256 pid = primePoolId();
    require !xvsUpdatedFor[u];
    mathint stake0 = userAmount(rt, pid, u) - userPending(rt, pid, u);
    f(e, args);
    mathint stake1 = userAmount(rt, pid, u) - userPending(rt, pid, u);
    assert stake1 != stake0 => xvsUpdatedFor[u] && stakeAtUpdateG[u] == stake1;
}

/* ---------- item 5: SP-20 ---------- */

definition isAclAdmin(method f) returns bool =
    f.selector == sig:add(address, uint256, address, uint256, uint256).selector ||
    f.selector == sig:set(address, uint256, uint256).selector ||
    f.selector == sig:setRewardAmountPerBlockOrSecond(address, uint256).selector ||
    f.selector == sig:setWithdrawalLockingPeriod(address, uint256, uint256).selector ||
    f.selector == sig:pause().selector ||
    f.selector == sig:resume().selector ||
    f.selector == sig:setBlocksPerYear(uint256).selector;

definition isOwnerAdmin(method f) returns bool =
    f.selector == sig:setPrimeToken(address, address, uint256).selector ||
    f.selector == sig:setXvsStore(address, address).selector ||
    f.selector == sig:setAccessControl(address).selector ||
    f.selector == sig:initializeTimeManager(bool, uint256).selector;

rule adminFunctionsRejectUnauthorized(env e, method f, calldataarg args) filtered { f -> isAclAdmin(f) || isOwnerAdmin(f) } {
    bool authorized = isAclAdmin(f) ? aclAllowedG(e.msg.sender) : e.msg.sender == admin();
    storage before = lastStorage;
    f@withrevert(e, args);
    assert !authorized => lastReverted || lastStorage[currentContract] == before[currentContract];
}

rule adminFunctionsSatisfy(env e, method f, calldataarg args) filtered { f -> isAclAdmin(f) || isOwnerAdmin(f) } {
    f@withrevert(e, args);
    satisfy !lastReverted;
}
