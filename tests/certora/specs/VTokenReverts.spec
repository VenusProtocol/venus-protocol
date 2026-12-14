import "VTokenSetup.spec";

/*
 * Step 3, item 10: SP-23 for the VToken user entry points, under the standard token model (which fits every
 * live underlying). A failed call returns a nonzero error code or reverts.
 *
 * Each entry point gets two directions:
 * - every documented condition makes the call fail;
 * - outside the documented conditions, the call succeeds. "Math error" is itself a documented condition, so this
 *   direction is checked on states where no amount can overflow (values below 2^128) and the exchange rate is
 *   computable. Each such bound is marked.
 * Rules start from a market already accrued in this block, so the accrual inside each call is a no-op
 * (`VToken.sol:577`). The rate cap revert of a stale market is checked on its own in `accrueRevertsOnRateCap`.
 *
 * Conditions decided inside the Comptroller hooks (paused action, unlisted market, caps, shortfall, oracle error,
 * Prime) reach the VToken only as the hook's return code, modelled here by the hook ghosts; their own checks are
 * Step 9. The unapproved delegate condition is SP-34 in VBep20.spec (`behalfNeedsApprovedDelegate`).
 */

using ERC20Standard as token;

methods {
    function token.balanceOf(address) external returns (uint256) envfree;
    function token.allowance(address, address) external returns (uint256) envfree;
}

definition BOUND() returns mathint = 2^128;
definition BORROW_RATE_MAX() returns uint256 = 5 * 10^12;

/// Start from a market already accrued in this block, so the call under test does not accrue again
function accrueFirst(env e) {
    // Safe: the start state is any storage, and a market accrued in this block is one of them (INV-6 allows
    // equality). This covers every state a successful prior `accrueInterest` leaves, without running it.
    require accrualBlockNumber() == e.block.number;
    // Safe: these functions are not payable, so a call with value reverts before any protocol check
    require e.msg.value == 0;
}

/// Market state where no protocol amount can overflow and the exchange rate is computable
function requireNoMathError() {
    // Math error is a documented failure (SP-23); this bound removes only states where it can occur
    require to_mathint(totalSupply()) < BOUND() && to_mathint(internalCash()) < BOUND();
    require to_mathint(totalBorrows()) < BOUND() && to_mathint(totalReserves()) < BOUND();
    require to_mathint(underlyingBalance()) < BOUND() && to_mathint(flashLoanAmount()) < BOUND();
    require initialExchangeRate() > 0 && to_mathint(initialExchangeRate()) < BOUND();
    // The exchange rate is computable and nonzero: cash plus borrows exceed reserves (INV-5 is the Halmos row)
    require totalSupply() > 0 => internalCash() + flashLoanAmount() + totalBorrows() > to_mathint(totalReserves());
    require exchangeRateStored() > 0;
    // INV-15, proved in VBep20.spec: the market holds at least its counted cash
    require internalCash() <= underlyingBalance();
    // `_setTreasuryData` keeps the treasury share below 100% (`SetterFacet.sol:475`)
    require treasuryPercentG < 10^18;
}

/* ---------- accrual ---------- */

/// SP-23 (rate cap): `accrueInterest` reverts when the model's borrow rate is above `borrowRateMaxMantissa`
rule accrueRevertsOnRateCap(env e) {
    uint256 rate = borrowRateG(cashWithFlashLoan(), totalBorrows(), totalReserves());
    bool stale = accrualBlockNumber() != e.block.number;
    accrueInterest@withrevert(e);
    assert stale && rate > BORROW_RATE_MAX() => lastReverted;
}

/// Vacuity for `accrueRevertsOnRateCap`: a passing case is reachable
rule accrueRevertsOnRateCapSatisfy(env e) {
    uint256 rate = borrowRateG(cashWithFlashLoan(), totalBorrows(), totalReserves());
    bool stale = accrualBlockNumber() != e.block.number;
    accrueInterest@withrevert(e);
    satisfy !lastReverted && stale;
}

/* ---------- mint ---------- */

/// SP-23 (mint): fails when the Comptroller rejects, the guard is held, or the token transfer fails; succeeds
/// otherwise
rule mintFailsOnlyAsDocumented(env e, uint256 amount) {
    accrueFirst(e);
    address s = e.msg.sender;
    bool rejected = mintAllowedG(s, amount) != 0;
    bool entered = !notEntered();
    uint256 allow = token.allowance(s, currentContract);
    bool transferFails = token.balanceOf(s) < amount || (allow != max_uint256 && allow < amount);

    uint256 err = mint@withrevert(e, amount);
    bool failed = lastReverted || err != 0;

    assert rejected || entered || transferFails => failed;
}

rule mintSucceedsOtherwise(env e, uint256 amount) {
    accrueFirst(e);
    requireNoMathError();
    require to_mathint(amount) < BOUND() && to_mathint(token.balanceOf(currentContract)) < BOUND();
    address s = e.msg.sender;
    uint256 allow = token.allowance(s, currentContract);
    require mintAllowedG(s, amount) == 0 && notEntered();
    require token.balanceOf(s) >= amount && (allow == max_uint256 || allow >= amount);
    // Math error (SP-23): the minter's balance cannot overflow
    require to_mathint(accountTokensOf(s)) < BOUND();

    uint256 err = mint@withrevert(e, amount);

    assert !lastReverted && err == 0;
}

/* ---------- redeem ---------- */

/// SP-23 (redeem): fails when the Comptroller rejects, the guard is held, the redeemer lacks the vTokens, or cash
/// is short
rule redeemFailsOnlyAsDocumented(env e, uint256 tokens) {
    accrueFirst(e);
    address s = e.msg.sender;
    bool rejected = redeemAllowedG(s, tokens) != 0;
    bool entered = !notEntered();
    bool noTokens = tokens > accountTokensOf(s);

    uint256 err = redeem@withrevert(e, tokens);
    bool failed = lastReverted || err != 0;

    assert rejected || entered || noTokens => failed;
}

/// Vacuity for `redeemFailsOnlyAsDocumented`: a passing case is reachable
rule redeemFailsOnlyAsDocumentedSatisfy(env e, uint256 tokens) {
    accrueFirst(e);
    address s = e.msg.sender;
    bool rejected = redeemAllowedG(s, tokens) != 0;
    bool entered = !notEntered();
    bool noTokens = tokens > accountTokensOf(s);

    uint256 err = redeem@withrevert(e, tokens);
    bool failed = lastReverted || err != 0;

    satisfy !failed && tokens > 0;
}

/// SP-23 (redeem, insufficient cash): a redeem whose underlying exceeds counted cash fails
rule redeemUnderlyingFailsOnShortCash(env e, uint256 amount) {
    accrueFirst(e);
    uint256 cash = internalCash();
    uint256 err = redeemUnderlying@withrevert(e, amount);
    bool failed = lastReverted || err != 0;
    assert amount > cash => failed;
}

/// Zero-burn guard, VToken side: a successful `redeemUnderlying` hands `redeemVerify` the amount paid out and the
/// vTokens actually burned. `redeemTokens` is rounded down (`VToken.sol:1141`), so a tiny amount can burn 0 vTokens;
/// `redeemVerifyRejectsZeroBurn` in ComptrollerPolicy.spec proves the Comptroller then reverts.
rule redeemUnderlyingReportsBurnToVerify(env e, uint256 amount) {
    accrueFirst(e);
    address s = e.msg.sender;
    // Safe: the ghost starts the call clean
    require !redeemVerifyCalledG;
    uint256 tokens0 = accountTokensOf(s);
    uint256 err = redeemUnderlying(e, amount);
    assert err == 0 => redeemVerifyCalledG && redeemVerifyAmountG == amount &&
        to_mathint(redeemVerifyTokensG) == tokens0 - accountTokensOf(s);
}

rule redeemUnderlyingReportsSatisfy(env e, uint256 amount) {
    accrueFirst(e);
    uint256 err = redeemUnderlying(e, amount);
    satisfy err == 0 && amount > 0 && redeemVerifyTokensG == 0;
}

/// SP-23 (Behalf entry points): each fails when its plain version's documented conditions hold for the account
/// acted for, or when the caller is not an approved delegate (borrow and redeem Behalf only)
rule behalfFailsOnlyAsDocumented(env e, method f, address account, uint256 amount) filtered {
    f -> f.selector == sig:borrowBehalf(address, uint256).selector ||
         f.selector == sig:redeemBehalf(address, uint256).selector ||
         f.selector == sig:redeemUnderlyingBehalf(address, uint256).selector ||
         f.selector == sig:mintBehalf(address, uint256).selector ||
         f.selector == sig:repayBorrowBehalf(address, uint256).selector
} {
    accrueFirst(e);
    address s = e.msg.sender;
    bool entered = !notEntered();
    bool approved = approvedDelegateG(account, s);
    uint256 allow = token.allowance(s, currentContract);
    bool documented;
    bool failed;
    if (f.selector == sig:borrowBehalf(address, uint256).selector) {
        documented = !approved || borrowAllowedG(account, amount) != 0 || amount > internalCash();
        uint256 err = borrowBehalf@withrevert(e, account, amount);
        failed = lastReverted || err != 0;
    } else if (f.selector == sig:redeemBehalf(address, uint256).selector) {
        documented = !approved || redeemAllowedG(account, amount) != 0 || amount > accountTokensOf(account);
        uint256 err = redeemBehalf@withrevert(e, account, amount);
        failed = lastReverted || err != 0;
    } else if (f.selector == sig:redeemUnderlyingBehalf(address, uint256).selector) {
        documented = !approved || amount > internalCash();
        uint256 err = redeemUnderlyingBehalf@withrevert(e, account, amount);
        failed = lastReverted || err != 0;
    } else if (f.selector == sig:mintBehalf(address, uint256).selector) {
        documented = account == 0 || mintAllowedG(account, amount) != 0 ||
            token.balanceOf(s) < amount || (allow != max_uint256 && allow < amount);
        uint256 err = mintBehalf@withrevert(e, account, amount);
        failed = lastReverted || err != 0;
    } else {
        uint256 debt = borrowBalanceStored(e, account);
        uint256 pay = amount >= debt ? debt : amount;
        documented = repayAllowedG(s, account, amount) != 0 ||
            token.balanceOf(s) < pay || (allow != max_uint256 && allow < pay);
        uint256 err = repayBorrowBehalf@withrevert(e, account, amount);
        failed = lastReverted || err != 0;
    }
    assert documented || entered => failed;
}

rule behalfSucceedsSatisfy(env e, method f, calldataarg args) filtered {
    f -> f.selector == sig:borrowBehalf(address, uint256).selector ||
         f.selector == sig:redeemBehalf(address, uint256).selector ||
         f.selector == sig:redeemUnderlyingBehalf(address, uint256).selector ||
         f.selector == sig:mintBehalf(address, uint256).selector ||
         f.selector == sig:repayBorrowBehalf(address, uint256).selector
} {
    accrueFirst(e);
    f@withrevert(e, args);
    satisfy !lastReverted;
}

/// Shared body of the redeem success rules; split on the treasury branch to keep each proof small
function redeemSucceeds(env e, uint256 tokens) {
    accrueFirst(e);
    requireNoMathError();
    address s = e.msg.sender;
    require redeemAllowedG(s, tokens) == 0 && notEntered();
    require tokens <= accountTokensOf(s);
    // INV-1, proved in VTokenAccounting.spec (`totalSupplyIsSumOfBalances`): one balance is at most `totalSupply`
    require accountTokensOf(s) <= totalSupply();
    // Insufficient cash is documented: require enough for the largest payout these tokens can make
    mathint payout = tokens * exchangeRateStored() / 10^18;
    require payout <= to_mathint(internalCash());
    // Math error (SP-23): the receiving balances cannot overflow
    require to_mathint(token.balanceOf(s)) < BOUND() && to_mathint(token.balanceOf(treasuryAddressG)) < BOUND();

    uint256 err = redeem@withrevert(e, tokens);

    assert !lastReverted && err == 0;
}

rule redeemSucceedsOtherwiseNoTreasuryFee(env e, uint256 tokens) {
    // Case split, not an assumption: the other branch is the next rule
    require treasuryPercentG == 0;
    redeemSucceeds(e, tokens);
}

rule redeemSucceedsOtherwiseWithTreasuryFee(env e, uint256 tokens) {
    // Case split, not an assumption: the other branch is the rule above
    require treasuryPercentG != 0;
    redeemSucceeds(e, tokens);
}

/* ---------- transferFrom ---------- */

/// SP-23 (transferFrom): fails when the Comptroller rejects, src equals dst, the spender lacks allowance, src lacks
/// the vTokens, dst would overflow, or the guard is held; succeeds otherwise (`VToken.sol:805-862`)
rule transferFromFailsOnlyAsDocumented(env e, address src, address dst, uint256 amount) {
    // Safe: `transferFrom` is not payable, so a call with value reverts before any protocol check
    require e.msg.value == 0;
    address spender = e.msg.sender;
    bool rejected = transferAllowedG(src, dst, amount) != 0;
    bool self = src == dst;
    bool noAllowance = spender != src && amount > allowance(src, spender);
    bool noTokens = amount > accountTokensOf(src);
    bool entered = !notEntered();
    // Math error (SP-23): the receiver's balance would overflow
    bool overflow = accountTokensOf(dst) + amount > max_uint256;

    bool ok = transferFrom@withrevert(e, src, dst, amount);
    bool failed = lastReverted || !ok;

    assert rejected || self || noAllowance || noTokens || entered || overflow <=> failed;
}

rule transferFromSatisfy(env e, address src, address dst, uint256 amount) {
    require e.msg.value == 0;
    bool ok = transferFrom@withrevert(e, src, dst, amount);
    bool reverted = lastReverted;
    satisfy !reverted && ok && amount > 0 && src != e.msg.sender;
}

/* ---------- borrow ---------- */

/// SP-23 (borrow): fails when the Comptroller rejects, the guard is held, or cash is short
rule borrowFailsOnlyAsDocumented(env e, uint256 amount) {
    accrueFirst(e);
    address s = e.msg.sender;
    bool rejected = borrowAllowedG(s, amount) != 0;
    bool entered = !notEntered();
    bool shortCash = amount > internalCash();

    uint256 err = borrow@withrevert(e, amount);
    bool failed = lastReverted || err != 0;

    assert rejected || entered || shortCash => failed;
}

rule borrowSucceedsOtherwise(env e, uint256 amount) {
    accrueFirst(e);
    requireNoMathError();
    address s = e.msg.sender;
    require to_mathint(amount) < BOUND();
    require borrowAllowedG(s, amount) == 0 && notEntered();
    require amount <= internalCash();
    // INV-3, proved in VTokenAccounting.spec: a borrower with principal has an interest index in (0, borrowIndex]
    require borrowPrincipalOf(s) != 0 => (borrowInterestIndexOf(s) != 0 && borrowInterestIndexOf(s) <= borrowIndex());
    // Math error (SP-23): the borrower's balance computation cannot overflow
    require to_mathint(borrowPrincipalOf(s)) < BOUND() && to_mathint(borrowIndex()) < BOUND();
    require to_mathint(token.balanceOf(s)) < BOUND();

    uint256 err = borrow@withrevert(e, amount);

    assert !lastReverted && err == 0;
}

/* ---------- repay ---------- */

/// SP-23 (repay): fails when the Comptroller rejects, the guard is held, or the token transfer of the capped
/// amount fails
rule repayFailsOnlyAsDocumented(env e, uint256 amount) {
    accrueFirst(e);
    address s = e.msg.sender;
    bool rejected = repayAllowedG(s, s, amount) != 0;
    bool entered = !notEntered();
    uint256 debt = borrowBalanceStored(e, s);
    uint256 pay = amount >= debt ? debt : amount;
    uint256 allow = token.allowance(s, currentContract);
    bool transferFails = token.balanceOf(s) < pay || (allow != max_uint256 && allow < pay);

    uint256 err = repayBorrow@withrevert(e, amount);
    bool failed = lastReverted || err != 0;

    assert rejected || entered || transferFails => failed;
}

/// Vacuity for `repayFailsOnlyAsDocumented`: a passing case is reachable
rule repayFailsOnlyAsDocumentedSatisfy(env e, uint256 amount) {
    accrueFirst(e);
    address s = e.msg.sender;
    bool rejected = repayAllowedG(s, s, amount) != 0;
    bool entered = !notEntered();
    uint256 debt = borrowBalanceStored(e, s);
    uint256 pay = amount >= debt ? debt : amount;
    uint256 allow = token.allowance(s, currentContract);
    bool transferFails = token.balanceOf(s) < pay || (allow != max_uint256 && allow < pay);

    uint256 err = repayBorrow@withrevert(e, amount);
    bool failed = lastReverted || err != 0;

    satisfy !failed && pay > 0;
}

/// SP-23 (repay, INV-4 excess): when the borrower's balance exceeds `totalBorrows`, a full repay reverts
/// (`VToken.sol:1429`)
rule repayRevertsOnTotalBorrowsUnderflow(env e, uint256 amount) {
    accrueFirst(e);
    // Safe: the market has no code path that calls its own `repayBorrow`; a self transfer would measure 0 received
    require e.msg.sender != currentContract;
    uint256 debt = borrowBalanceStored(e, e.msg.sender);
    uint256 pay = amount >= debt ? debt : amount;
    uint256 borrows = totalBorrows();
    uint256 err = repayBorrow@withrevert(e, amount);
    bool failed = lastReverted || err != 0;
    assert pay > borrows => failed;
}

rule repaySucceedsOtherwise(env e, uint256 amount) {
    accrueFirst(e);
    requireNoMathError();
    address s = e.msg.sender;
    // Safe: the market has no code path that calls its own `repayBorrow`
    require s != currentContract;
    require repayAllowedG(s, s, amount) == 0 && notEntered();
    // INV-3, proved in VTokenAccounting.spec
    require borrowPrincipalOf(s) != 0 => (borrowInterestIndexOf(s) != 0 && borrowInterestIndexOf(s) <= borrowIndex());
    // Math error (SP-23): the borrow balance computation cannot overflow
    require to_mathint(borrowPrincipalOf(s)) < BOUND() && to_mathint(borrowIndex()) < BOUND();
    uint256 debt = borrowBalanceStored(e, s);
    uint256 pay = amount >= debt ? debt : amount;
    // The INV-4 excess is documented (`repayRevertsOnTotalBorrowsUnderflow`)
    require pay <= totalBorrows();
    uint256 allow = token.allowance(s, currentContract);
    require token.balanceOf(s) >= pay && (allow == max_uint256 || allow >= pay);

    uint256 err = repayBorrow@withrevert(e, amount);

    assert !lastReverted && err == 0;
}

/* ---------- transfer ---------- */

/// SP-23 (transfer): fails when the Comptroller rejects, the transfer is to oneself, the sender lacks the
/// vTokens, or the guard is held; succeeds otherwise
rule transferFailsOnlyAsDocumented(env e, address dst, uint256 amount) {
    require e.msg.value == 0;
    address s = e.msg.sender;
    bool rejected = transferAllowedG(s, dst, amount) != 0;
    bool self = s == dst;
    bool noTokens = amount > accountTokensOf(s);
    bool entered = !notEntered();
    // Math error (SP-23): the receiver's balance would overflow
    bool overflow = accountTokensOf(dst) + amount > max_uint256;

    bool ok = transfer@withrevert(e, dst, amount);
    bool failed = lastReverted || !ok;

    assert rejected || self || noTokens || entered || overflow <=> failed;
}

/* ---------- seize ---------- */

/// SP-23 (seize): fails when the Comptroller rejects, borrower equals liquidator, the borrower holds too few
/// vTokens, or the guard is held; succeeds otherwise
rule seizeFailsOnlyAsDocumented(env e, address liquidator, address borrower, uint256 tokens) {
    require e.msg.value == 0;
    bool rejected = seizeAllowedG(liquidator, borrower, tokens) != 0;
    bool same = liquidator == borrower;
    bool tooMuch = tokens > accountTokensOf(borrower);
    bool entered = !notEntered();
    bool overflow = accountTokensOf(liquidator) + tokens > max_uint256;

    uint256 err = seize@withrevert(e, liquidator, borrower, tokens);
    bool failed = lastReverted || err != 0;

    assert rejected || same || tooMuch || entered || overflow <=> failed;
}

/* ---------- vacuity ---------- */

/// Vacuity for the "fails as documented" rules: each documented failure is reachable, and so is a success
rule mintFailsSatisfy(env e, uint256 amount) {
    accrueFirst(e);
    require notEntered() && mintAllowedG(e.msg.sender, amount) == 0;
    uint256 err = mint@withrevert(e, amount);
    bool reverted = lastReverted;
    satisfy reverted && token.balanceOf(e.msg.sender) < amount;
}

rule mintSucceedsSatisfy(env e, uint256 amount) {
    accrueFirst(e);
    requireNoMathError();
    uint256 err = mint(e, amount);
    satisfy err == 0 && amount > 0;
}

rule redeemUnderlyingShortCashSatisfy(env e, uint256 amount) {
    accrueFirst(e);
    uint256 cash = internalCash();
    uint256 err = redeemUnderlying@withrevert(e, amount);
    bool reverted = lastReverted;
    satisfy reverted && amount > cash && redeemAllowedG(e.msg.sender, 0) == 0;
}

rule redeemSucceedsSatisfy(env e, uint256 tokens) {
    accrueFirst(e);
    requireNoMathError();
    uint256 err = redeem(e, tokens);
    satisfy err == 0 && tokens > 0;
}

rule borrowFailsSatisfy(env e, uint256 amount) {
    accrueFirst(e);
    uint256 cash = internalCash();
    require notEntered() && borrowAllowedG(e.msg.sender, amount) == 0;
    borrow@withrevert(e, amount);
    bool reverted = lastReverted;
    satisfy reverted && amount > cash;
}

rule borrowSucceedsSatisfy(env e, uint256 amount) {
    accrueFirst(e);
    requireNoMathError();
    uint256 err = borrow(e, amount);
    satisfy err == 0 && amount > 0;
}

rule repayUnderflowSatisfy(env e, uint256 amount) {
    accrueFirst(e);
    require e.msg.sender != currentContract;
    uint256 debt = borrowBalanceStored(e, e.msg.sender);
    uint256 borrows = totalBorrows();
    repayBorrow@withrevert(e, amount);
    bool reverted = lastReverted;
    satisfy reverted && amount >= debt && debt > borrows;
}

rule transferFailsSatisfy(env e, address dst, uint256 amount) {
    require e.msg.value == 0;
    bool ok = transfer@withrevert(e, dst, amount);
    bool reverted = lastReverted;
    satisfy !reverted && ok && amount > 0;
}

rule seizeFailsSatisfy(env e, address liquidator, address borrower, uint256 tokens) {
    require e.msg.value == 0;
    uint256 err = seize@withrevert(e, liquidator, borrower, tokens);
    bool reverted = lastReverted;
    satisfy !reverted && err == 0 && tokens > 0;
}

rule repaySucceedsSatisfy(env e, uint256 amount) {
    accrueFirst(e);
    requireNoMathError();
    require e.msg.sender != currentContract;
    uint256 err = repayBorrow(e, amount);
    satisfy err == 0 && amount > 0 && borrowPrincipalOf(e.msg.sender) == 0;
}

/* ---------- _addReserves ---------- */

/// SP-23 (`_addReserves`): fails when the guard is held or the token transfer fails
rule addReservesFailsOnlyAsDocumented(env e, uint256 amount) {
    accrueFirst(e);
    address s = e.msg.sender;
    bool entered = !notEntered();
    uint256 allow = token.allowance(s, currentContract);
    bool transferFails = token.balanceOf(s) < amount || (allow != max_uint256 && allow < amount);

    uint256 err = _addReserves@withrevert(e, amount);
    bool failed = lastReverted || err != 0;

    assert entered || transferFails => failed;
}

rule addReservesSatisfy(env e, uint256 amount) {
    accrueFirst(e);
    uint256 err = _addReserves@withrevert(e, amount);
    satisfy !lastReverted && err == 0 && amount > 0;
}
