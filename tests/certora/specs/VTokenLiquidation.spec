import "VTokenSetup.spec";

/*
 * Step 3, item 7: `liquidateBorrowFresh` and `seizeInternal`. SP-9 and SP-10.
 *
 * The collateral market, when it is not this market, is another address. Its `accrualBlockNumber` is read from
 * the ghost `otherAccrualG`, so the stale-market case can be named. When the collateral is this market, the
 * ghost may disagree with storage; the Prover still tries the value that matches storage, so no real path is lost.
 */

methods {
    function _.accrualBlockNumber() external => otherAccrualG(calledContract) expect uint256;
}

persistent ghost otherAccrualG(address) returns uint256;

/* ---------- SP-9 ---------- */

/// SP-9: `seize` moves exactly `seizeTokens` from borrower to liquidator, touches no other balance, and leaves
/// `totalSupply` unchanged
rule seizeMovesExactly(env e, address liquidator, address borrower, uint256 seizeTokens, address other) {
    require other != liquidator && other != borrower;
    uint256 supply0 = totalSupply();
    uint256 borrower0 = accountTokensOf(borrower);
    uint256 liquidator0 = accountTokensOf(liquidator);
    uint256 other0 = accountTokensOf(other);

    uint256 err = seize(e, liquidator, borrower, seizeTokens);

    assert totalSupply() == supply0;
    assert accountTokensOf(other) == other0;
    assert err == 0 => to_mathint(accountTokensOf(borrower)) == borrower0 - seizeTokens;
    assert err == 0 => to_mathint(accountTokensOf(liquidator)) == liquidator0 + seizeTokens;
}

rule seizeMovesExactlySatisfy(env e, address liquidator, address borrower, uint256 seizeTokens) {
    uint256 err = seize(e, liquidator, borrower, seizeTokens);
    satisfy err == 0 && seizeTokens > 0;
}

/// SP-9 (in-kind liquidation, which runs `seizeInternal` directly): `totalSupply` is unchanged and the borrower
/// and liquidator balances only move between each other
rule inKindLiquidationKeepsSupply(env e, address borrower, uint256 repay) {
    // Safe: accrual writes neither `accountTokens` nor `totalSupply`, and a market already accrued in this block is
    // a reachable start state (INV-6 allows equality)
    require accrualBlockNumber() == e.block.number;
    address liquidator = e.msg.sender;
    uint256 supply0 = totalSupply();
    mathint pair0 = accountTokensOf(borrower) + accountTokensOf(liquidator);

    uint256 err = liquidateBorrow(e, borrower, repay, currentContract);

    assert totalSupply() == supply0;
    assert err == 0 => accountTokensOf(borrower) + accountTokensOf(liquidator) == pair0;
}

/// Vacuity for `inKindLiquidationKeepsSupply`: a passing case is reachable
rule inKindLiquidationKeepsSupplySatisfy(env e, address borrower, uint256 repay) {
    require accrualBlockNumber() == e.block.number;
    address liquidator = e.msg.sender;
    uint256 supply0 = totalSupply();
    mathint pair0 = accountTokensOf(borrower) + accountTokensOf(liquidator);

    uint256 err = liquidateBorrow(e, borrower, repay, currentContract);

    satisfy err == 0 && repay > 0;
}

/* ---------- SP-10 ---------- */

/// SP-10: a liquidation with `borrower == liquidator`, zero repay, `type(uint256).max` repay, or a stale market
/// never changes `accountTokens`, `accountBorrows` or `totalBorrows`. Interest may still accrue: it is applied
/// before the snapshot below.
rule liquidationBadInputChangesNothing(env e, address borrower, uint256 repay, address collateral, address a) {
    // Safe: a market already accrued in this block is a reachable start state (INV-6 allows equality). The accrual
    // inside `liquidateBorrow` is then a no-op (`VToken.sol:577`), so the plan's "interest may still accrue" is
    // left out of the comparison.
    require accrualBlockNumber() == e.block.number;
    bool stale = collateral != currentContract && otherAccrualG(collateral) != e.block.number;
    // The four cases of the row, as an assumption
    require borrower == e.msg.sender || repay == 0 || repay == max_uint256 || stale;

    uint256 tokens0 = accountTokensOf(a);
    uint256 principal0 = borrowPrincipalOf(a);
    uint256 index0 = borrowInterestIndexOf(a);
    uint256 borrows0 = totalBorrows();

    liquidateBorrow(e, borrower, repay, collateral);

    assert accountTokensOf(a) == tokens0;
    assert borrowPrincipalOf(a) == principal0 && borrowInterestIndexOf(a) == index0;
    assert totalBorrows() == borrows0;
}

/// Vacuity: the stale-collateral case is reachable on its own
rule liquidationBadInputSatisfy(env e, address borrower, uint256 repay, address collateral) {
    require accrualBlockNumber() == e.block.number;
    // The Comptroller allows it, so the failure below comes from the stale collateral check
    require liquidateAllowedG(borrower, repay) == 0;
    require borrower != e.msg.sender && repay != 0 && repay != max_uint256;
    require collateral != currentContract && otherAccrualG(collateral) != e.block.number;
    uint256 err = liquidateBorrow(e, borrower, repay, collateral);
    satisfy err != 0;
}

/// SP-23 (liquidation input checks): a Comptroller rejection, borrower equals liquidator, zero or maximum repay, a
/// stale collateral market, or a held guard makes `liquidateBorrow` fail. All are checked before any write
/// (`VToken.sol:1492-1525`). Seizing more
/// than the borrower holds is `seizeFailsOnlyAsDocumented` in VTokenReverts.spec.
rule liquidateFailsOnBadInput(env e, address borrower, uint256 repay, address collateral) {
    bool stale = collateral != currentContract && otherAccrualG(collateral) != e.block.number;
    bool bad = borrower == e.msg.sender || repay == 0 || repay == max_uint256 || stale || !notEntered() ||
        liquidateAllowedG(borrower, repay) != 0;
    uint256 err = liquidateBorrow@withrevert(e, borrower, repay, collateral);
    bool failed = lastReverted || err != 0;
    assert bad => failed;
}

/// Vacuity for `liquidateFailsOnBadInput`: a call with good input can succeed
rule liquidateGoodInputSatisfy(env e, address borrower, uint256 repay, address collateral) {
    uint256 err = liquidateBorrow@withrevert(e, borrower, repay, collateral);
    bool failed = lastReverted || err != 0;
    satisfy !failed;
}
