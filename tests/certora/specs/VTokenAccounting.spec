import "VTokenSetup.spec";

/*
 * Step 3: VToken accounting. INV-1, INV-2, INV-3, INV-6, and the Step 3 items that carry no plan ID
 * (3.1 accrual errors, 3.4 borrow, 3.6 self transfer, 3.8 reserve moves).
 * Exact borrow, repay, redeem and accrual amounts (INV-4, INV-14, SP-17) are in VTokenAmounts.spec.
 */

/* ---------- INV-1 ---------- */

/// Sum of `accountTokens` over all accounts
ghost mathint sumBalances {
    init_state axiom sumBalances == 0;
}

hook Sstore accountTokens[KEY address a] uint256 newBal (uint256 oldBal) {
    sumBalances = sumBalances + newBal - oldBal;
}

/// INV-1: `totalSupply` equals the sum of `accountTokens` over all accounts
invariant totalSupplyIsSumOfBalances()
    to_mathint(totalSupply()) == sumBalances;

/* ---------- INV-2 ---------- */

/// INV-2 (second half): `borrowIndex` is at least 1e18 once the market is initialized. Before `initialize` it is 0,
/// and `initialize` is the only function that moves it off 0.
invariant borrowIndexZeroOrAtLeastOne()
    borrowIndex() == 0 || borrowIndex() >= 10^18;

/// INV-2 (first half): `borrowIndex` never decreases
rule borrowIndexNeverDecreases(env e, method f, calldataarg args) filtered { f -> !f.isView } {
    uint256 before = borrowIndex();
    f(e, args);
    assert borrowIndex() >= before;
}

/* ---------- INV-3 ---------- */

/// INV-3: every borrower with nonzero principal has a nonzero `interestIndex` that is at most `borrowIndex`
invariant interestIndexValid(address a)
    borrowPrincipalOf(a) != 0 => (borrowInterestIndexOf(a) != 0 && borrowInterestIndexOf(a) <= borrowIndex())
    {
        preserved {
            // Safe: see `requireInitialized` in VTokenSetup.spec
            requireInitialized();
        }
        // `initialize` runs only when `borrowIndex` is 0, so the initialized assumption would make it vacuous. It is
        // not needed there: with `borrowIndex` 0 the pre-state forces `principal(a) == 0`, and `initialize` does not
        // write `accountBorrows`.
        preserved initialize(address u, address c, address m, uint256 r, string n, string sym, uint8 d) with (env e) {}
        preserved initialize(address c, address m, uint256 r, string n, string sym, uint8 d) with (env e) {}
    }

/* ---------- INV-6 ---------- */

/// INV-6: `accrualBlockNumber <= block.number`, and it only moves forward
rule accrualBlockNumberMonotonic(env e, method f, calldataarg args) filtered { f -> !f.isView } {
    uint256 before = accrualBlockNumber();
    // Safe: the invariant's own pre-state. Global assumption (plan section 1): `block.number` only increases, so
    // a stored block number is never in the future.
    require before <= e.block.number;
    f(e, args);
    assert accrualBlockNumber() >= before;
    assert accrualBlockNumber() <= e.block.number;
}

/* ---------- Step 3.1 ---------- */

/// Step 3.1 (with INV-2 and INV-6): every early error return of `accrueInterest` leaves storage unchanged
rule accrueInterestErrorChangesNothing(env e) {
    uint256 block0 = accrualBlockNumber();
    uint256 index0 = borrowIndex();
    uint256 borrows0 = totalBorrows();
    uint256 reserves0 = totalReserves();
    uint256 cash0 = internalCash();
    uint256 reduceBlock0 = reduceReservesBlockNumber();

    uint256 err = accrueInterest(e);

    assert err != 0 => (
        accrualBlockNumber() == block0 && borrowIndex() == index0 && totalBorrows() == borrows0 &&
        totalReserves() == reserves0 && internalCash() == cash0 && reduceReservesBlockNumber() == reduceBlock0
    );
}

rule accrueInterestErrorSatisfy(env e) {
    uint256 err = accrueInterest(e);
    satisfy err != 0;
}

/* ---------- Step 3.4 ---------- */

/// Step 3.4: a successful borrow grows `totalBorrows` by exactly `borrowAmount`, measured after the call's own
/// accrual
rule borrowGrowsTotalBorrowsExactly(env e, uint256 amount) {
    // Safe: the start state is any storage, and a market already accrued in this block is one of them (INV-6 allows
    // equality). The accrual inside `borrow` is then a no-op (`VToken.sol:577`), so the difference below is the
    // borrow alone.
    require accrualBlockNumber() == e.block.number;
    uint256 before = totalBorrows();

    uint256 err = borrow(e, amount);

    assert err == 0 => to_mathint(totalBorrows()) == before + amount;
}

/// Vacuity for `borrowGrowsTotalBorrowsExactly`: a passing case is reachable
rule borrowGrowsTotalBorrowsExactlySatisfy(env e, uint256 amount) {
    // Safe: the start state is any storage, and a market already accrued in this block is one of them (INV-6 allows
    // equality). The accrual inside `borrow` is then a no-op (`VToken.sol:577`), so the difference below is the
    // borrow alone.
    require accrualBlockNumber() == e.block.number;
    uint256 before = totalBorrows();

    uint256 err = borrow(e, amount);

    satisfy err == 0 && amount > 0;
}

/* ---------- Step 3.6 ---------- */

/// Step 3.6: a transfer to oneself is rejected (`src == dst` returns `BAD_INPUT`) and moves nothing
rule selfTransferRejected(env e, address src, uint256 amount) {
    uint256 bal = accountTokensOf(src);
    uint256 allow = allowance(src, e.msg.sender);

    bool ok = transferFrom(e, src, src, amount);

    assert !ok;
    assert accountTokensOf(src) == bal && allowance(src, e.msg.sender) == allow;
}

/// Step 3.6, direct `transfer` to oneself
rule selfTransferViaTransferRejected(env e, uint256 amount) {
    uint256 bal = accountTokensOf(e.msg.sender);
    bool ok = transfer(e, e.msg.sender, amount);
    assert !ok && accountTokensOf(e.msg.sender) == bal;
}

rule selfTransferViaTransferSatisfy(env e, uint256 amount) {
    // The rejection comes from the `src == dst` check, not the Comptroller
    require transferAllowedG(e.msg.sender, e.msg.sender, amount) == 0;
    bool ok = transfer(e, e.msg.sender, amount);
    satisfy !ok && amount > 0;
}

rule selfTransferRejectedSatisfy(env e, address src, uint256 amount) {
    // The rejection comes from the `src == dst` check, not the Comptroller
    require transferAllowedG(src, src, amount) == 0;
    bool ok = transferFrom(e, src, src, amount);
    satisfy !ok && amount > 0;
}

/* ---------- Step 3.8 ---------- */

/// Step 3.8: `_addReserves` raises reserves by exactly the underlying the market received
rule addReservesMovesExactly(env e, uint256 amount) {
    // Safe: a market already accrued in this block, as in `borrowGrowsTotalBorrowsExactly`
    require accrualBlockNumber() == e.block.number;
    uint256 reserves0 = totalReserves();
    uint256 cash0 = internalCash();

    uint256 err = _addReserves(e, amount);

    assert err == 0 => totalReserves() - reserves0 == internalCash() - cash0;
}

/// Vacuity for `addReservesMovesExactly`: a passing case is reachable
rule addReservesMovesExactlySatisfy(env e, uint256 amount) {
    // Safe: a market already accrued in this block, as in `borrowGrowsTotalBorrowsExactly`
    require accrualBlockNumber() == e.block.number;
    uint256 reserves0 = totalReserves();
    uint256 cash0 = internalCash();

    uint256 err = _addReserves(e, amount);

    satisfy err == 0 && amount > 0;
}

/// Step 3.8: `_reduceReserves` lowers reserves by exactly the amount asked, unless this block's accrual already
/// moved reserves to ProtocolShareReserve, in which case it returns success without a second reduction
/// (`VToken.sol:259`)
rule reduceReservesMovesExactly(env e, uint256 amount) {
    // Safe: a market already accrued in this block, as in `borrowGrowsTotalBorrowsExactly`
    require accrualBlockNumber() == e.block.number;
    // Safe: the admin is the governance Timelock and the Comptroller is the Unitroller, never ProtocolShareReserve,
    // so its call back cannot run `sweepTokenAndSync` or the flash loan transfers, which also move cash
    require admin() != psr && comptroller() != psr;
    uint256 reserves0 = totalReserves();
    uint256 cash0 = internalCash();
    bool reducedThisBlock = reduceReservesBlockNumber() == e.block.number;

    uint256 err = _reduceReserves(e, amount);

    assert err == 0 && !reducedThisBlock => to_mathint(totalReserves()) == reserves0 - amount;
    assert err == 0 && !reducedThisBlock => to_mathint(internalCash()) == cash0 - amount;
    assert err == 0 && reducedThisBlock => totalReserves() == reserves0;
}

/// Vacuity for `reduceReservesMovesExactly`: a passing case is reachable
rule reduceReservesMovesExactlySatisfy(env e, uint256 amount) {
    // Safe: a market already accrued in this block, as in `borrowGrowsTotalBorrowsExactly`
    require accrualBlockNumber() == e.block.number;
    uint256 reserves0 = totalReserves();
    bool reducedThisBlock = reduceReservesBlockNumber() == e.block.number;

    uint256 err = _reduceReserves(e, amount);

    satisfy err == 0 && !reducedThisBlock && amount > 0;
}

/// Step 3.8: adding or reducing reserves keeps reserves covered by cash plus borrows
rule reserveMovesKeepReservesCovered(env e, method f, calldataarg args) filtered {
    f -> f.selector == sig:_addReserves(uint256).selector || f.selector == sig:_reduceReserves(uint256).selector
} {
    // Safe: a market already accrued in this block, as in `borrowGrowsTotalBorrowsExactly`; this item is about the
    // Fresh functions, and accrual is INV-5 (Halmos)
    require accrualBlockNumber() == e.block.number;
    // Safe: see `reduceReservesMovesExactly`
    require admin() != psr && comptroller() != psr;
    // Safe: the property's own pre-state
    require to_mathint(internalCash()) + flashLoanAmount() + totalBorrows() >= to_mathint(totalReserves());
    f(e, args);
    assert to_mathint(internalCash()) + flashLoanAmount() + totalBorrows() >= to_mathint(totalReserves());
}

rule reserveMovesKeepReservesCoveredSatisfy(env e, method f, calldataarg args) filtered {
    f -> f.selector == sig:_addReserves(uint256).selector || f.selector == sig:_reduceReserves(uint256).selector
} {
    require accrualBlockNumber() == e.block.number;
    uint256 reserves0 = totalReserves();
    f(e, args);
    satisfy totalReserves() != reserves0;
}

/* ---------- vacuity for the invariants and parametric rules ---------- */

/// Vacuity for INV-1: a mint that creates supply is reachable
rule totalSupplyIsSumOfBalancesSatisfy(env e, uint256 amount) {
    // The invariant's pre-state, so the witness is a preserving mint rather than a chosen ghost value
    require to_mathint(totalSupply()) == sumBalances;
    uint256 err = mint(e, amount);
    satisfy err == 0 && totalSupply() > 0 && to_mathint(totalSupply()) == sumBalances;
}

/// Vacuity for INV-2 and INV-3: an accrual that raises the index, and a borrower recorded at it
rule borrowIndexNeverDecreasesSatisfy(env e) {
    uint256 before = borrowIndex();
    accrueInterest(e);
    satisfy borrowIndex() > before && before >= 10^18;
}

rule interestIndexValidSatisfy(env e, uint256 amount) {
    requireInitialized();
    uint256 err = borrow(e, amount);
    satisfy err == 0 && borrowPrincipalOf(e.msg.sender) != 0 && borrowInterestIndexOf(e.msg.sender) == borrowIndex();
}

/// Vacuity for INV-6: the accrual block moves forward
rule accrualBlockNumberMonotonicSatisfy(env e) {
    uint256 before = accrualBlockNumber();
    // Safe: the same pre-state as `accrualBlockNumberMonotonic`
    require before <= e.block.number;
    accrueInterest(e);
    satisfy accrualBlockNumber() > before;
}
