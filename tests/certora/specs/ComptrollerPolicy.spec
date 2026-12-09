import "ComptrollerSetup.spec";
import "ComptrollerFlashNondet.spec";

/*
 * Step 9: the policy hooks (PolicyFacet). SP-3, SP-4 and SP-12 are not in the Certora list (plan section 7), so the
 * hooks are checked here for INV-12, SP-1, SP-6, SP-7, SP-11, the seize checks and the pause part of SP-20.
 * The Lens is a ghost keyed by its arguments (ComptrollerSetup.spec); its math is Step 8. Weighting 0 is
 * USE_COLLATERAL_FACTOR and 1 is USE_LIQUIDATION_THRESHOLD.
 */

definition MINT() returns uint256 = 0;
definition REDEEM() returns uint256 = 1;
definition BORROW() returns uint256 = 2;
definition REPAY() returns uint256 = 3;
definition SEIZE() returns uint256 = 4;
definition LIQUIDATE() returns uint256 = 5;
definition TRANSFER() returns uint256 = 6;

/* ---------- item 1: mintAllowed (INV-12 supply cap, SP-21 hook part) ---------- */

/// INV-12 (mint) and the hook part of SP-21: a mint is allowed only on a listed, unpaused market with a nonzero
/// cap, and only if supply valued at the stored exchange rate (rounded down) plus the amount stays within the cap
rule mintAllowedChecks(env e, address vToken, address minter, uint256 amount) {
    bool paused = protocolPaused() || actionPausedFlag(vToken, MINT());
    uint256 cap = supplyCaps(vToken);
    mathint supplyValue = (vExchangeRateG(vToken) * vTotalSupplyG(vToken)) / 10^18;
    uint256 err = mintAllowed@withrevert(e, vToken, minter, amount);
    bool ok = !lastReverted && err == 0;
    assert ok => !paused && marketListed(0, vToken) && cap != 0;
    assert ok => supplyValue + amount <= to_mathint(cap);
}

rule mintAllowedSatisfy(env e, address vToken, address minter, uint256 amount) {
    uint256 err = mintAllowed(e, vToken, minter, amount);
    satisfy err == 0 && amount > 0;
}

/* ---------- item 2: redeemAllowed, transferAllowed (SP-1) ---------- */

/// SP-1 (redeem and transfer): for an account in the market, the hook allows the move only if the Lens reports no
/// error and no shortfall after removing those vTokens, under the collateral factor weighting
rule redeemAllowedNoShortfall(env e, address vToken, address redeemer, uint256 tokens) {
    bool member = membership(vToken, redeemer);
    bool paused = protocolPaused() || actionPausedFlag(vToken, REDEEM());
    uint256 err = redeemAllowed@withrevert(e, vToken, redeemer, tokens);
    bool ok = !lastReverted && err == 0;
    assert ok => !paused && marketListed(0, vToken);
    assert ok && member =>
        lensErrG(redeemer, vToken, tokens, 0, 0) == 0 && lensShortfallG(redeemer, vToken, tokens, 0, 0) == 0;
}

rule transferAllowedNoShortfall(env e, address vToken, address src, address dst, uint256 tokens) {
    bool member = membership(vToken, src);
    bool paused = protocolPaused() || actionPausedFlag(vToken, TRANSFER());
    uint256 err = transferAllowed@withrevert(e, vToken, src, dst, tokens);
    bool ok = !lastReverted && err == 0;
    assert ok => !paused && marketListed(0, vToken);
    assert ok && member =>
        lensErrG(src, vToken, tokens, 0, 0) == 0 && lensShortfallG(src, vToken, tokens, 0, 0) == 0;
}

rule redeemTransferSatisfy(env e, address vToken, address src, address dst, uint256 tokens) {
    require membership(vToken, src);
    uint256 err = transferAllowed(e, vToken, src, dst, tokens);
    satisfy err == 0 && tokens > 0;
}

/* ---------- item 3: borrowAllowed (SP-1, INV-12 borrow cap, auto enter) ---------- */

/// SP-1 (borrow), INV-12 (borrow cap) and the auto enter rule: an allowed borrow has nonzero prices, keeps total
/// borrows within a nonzero cap, leaves no shortfall, and only the VToken itself can enter the borrower
rule borrowAllowedChecks(env e, address vToken, address borrower, uint256 amount) {
    bool wasMember = membership(vToken, borrower);
    bool paused = protocolPaused() || actionPausedFlag(vToken, BORROW());
    uint256 cap = borrowCaps(vToken);
    mathint borrows = vTotalBorrowsG(vToken);
    uint256 err = borrowAllowed@withrevert(e, vToken, borrower, amount);
    bool reverted = lastReverted;
    bool ok = !reverted && err == 0;
    assert ok => !paused && marketListed(0, vToken) && cap != 0;
    assert ok => borrows + amount <= to_mathint(cap);
    assert ok => boundedCollateralPriceG[vToken] != 0 && boundedDebtPriceG[vToken] != 0;
    assert ok => lensErrG(borrower, vToken, 0, amount, 0) == 0 && lensShortfallG(borrower, vToken, 0, amount, 0) == 0;
    assert !reverted && !wasMember && membership(vToken, borrower) => e.msg.sender == vToken;
}

rule borrowAllowedChecksSatisfy(env e, address vToken, address borrower, uint256 amount) {
    bool wasMember = membership(vToken, borrower);
    uint256 err = borrowAllowed(e, vToken, borrower, amount);
    satisfy err == 0 && !wasMember;
}

/* ---------- item 4: liquidateBorrowAllowed (SP-6, SP-7, SP-11) ---------- */

/// SP-6, SP-7 and SP-11. Borrow balance: the VToken's stored balance, or the VAI repay amount for VAI debt.
rule liquidateAllowedChecks(env e, address borrowed, address collateral, address liquidator, address borrower, uint256 repay) {
    address liqContract = liquidatorContract();
    bool forced = isForcedLiquidationEnabled(borrowed) || isForcedLiquidationEnabledForUser(borrower, borrowed);
    uint256 balance = borrowed == vaiController() ? vaiRepayG(borrower) : borrowBalanceG(borrowed, borrower);
    uint256 err = liquidateBorrowAllowed@withrevert(e, borrowed, collateral, liquidator, borrower, repay);
    bool ok = !lastReverted && err == 0;
    // SP-11
    assert ok && liqContract != 0 => liquidator == liqContract;
    // SP-6: without forced liquidation, shortfall under the liquidation threshold weighting at spot prices
    assert ok && !forced => lensErrG(borrower, 0, 0, 0, 1) == 0 && lensShortfallG(borrower, 0, 0, 0, 1) > 0;
    // SP-7
    assert ok && !forced => to_mathint(repay) <= (closeFactorMantissa() * balance) / 10^18;
    assert ok && forced => repay <= balance;
    assert ok => !protocolPaused() && !actionPausedFlag(borrowed, LIQUIDATE()) && marketListed(0, collateral);
}

rule liquidateAllowedSatisfy(env e, address borrowed, address collateral, address liquidator, address borrower, uint256 repay) {
    uint256 err = liquidateBorrowAllowed(e, borrowed, collateral, liquidator, borrower, repay);
    satisfy err == 0 && repay > 0 && !isForcedLiquidationEnabled(borrowed);
}

/* ---------- item 5: seizeAllowed ---------- */

/// Seize is allowed only when the collateral market is listed and entered by the borrower, the borrowed market is
/// listed (or is the VAI controller), and both report the same Comptroller
rule seizeAllowedChecks(env e, address collateral, address borrowed, address liquidator, address borrower, uint256 tokens) {
    bool paused = protocolPaused() || actionPausedFlag(collateral, SEIZE());
    uint256 err = seizeAllowed@withrevert(e, collateral, borrowed, liquidator, borrower, tokens);
    bool ok = !lastReverted && err == 0;
    assert ok => !paused && marketListed(0, collateral) && membership(collateral, borrower);
    assert ok => borrowed == vaiController() || marketListed(0, borrowed);
    assert ok => vComptrollerG(collateral) == vComptrollerG(borrowed);
}

rule seizeAllowedSatisfy(env e, address collateral, address borrowed, address liquidator, address borrower, uint256 tokens) {
    uint256 err = seizeAllowed(e, collateral, borrowed, liquidator, borrower, tokens);
    satisfy err == 0 && borrowed != collateral;
}

/* ---------- item 6: pause part of SP-20 for every hook ---------- */

/// Every hook reverts while the protocol is paused or its action is paused on its market
rule hooksRevertWhenPaused(env e, address vToken, address other, address a, address b, uint256 amount, uint8 which) {
    require which <= 5;
    bool protocol = protocolPaused();
    if (which == 0) {
        bool p = actionPausedFlag(vToken, MINT());
        mintAllowed@withrevert(e, vToken, a, amount);
        assert (protocol || p) => lastReverted;
    } else if (which == 1) {
        bool p = actionPausedFlag(vToken, REDEEM());
        redeemAllowed@withrevert(e, vToken, a, amount);
        assert (protocol || p) => lastReverted;
    } else if (which == 2) {
        bool p = actionPausedFlag(vToken, BORROW());
        borrowAllowed@withrevert(e, vToken, a, amount);
        assert (protocol || p) => lastReverted;
    } else if (which == 3) {
        bool p = actionPausedFlag(vToken, REPAY());
        repayBorrowAllowed@withrevert(e, vToken, a, b, amount);
        assert (protocol || p) => lastReverted;
    } else if (which == 4) {
        bool p = actionPausedFlag(vToken, SEIZE());
        seizeAllowed@withrevert(e, vToken, other, a, b, amount);
        assert (protocol || p) => lastReverted;
    } else {
        bool p = actionPausedFlag(vToken, TRANSFER()) ;
        transferAllowed@withrevert(e, vToken, a, b, amount);
        assert (protocol || p) => lastReverted;
    }
}

rule liquidateRevertsWhenPaused(env e, address borrowed, address collateral, address liquidator, address borrower, uint256 repay) {
    bool p = protocolPaused() || actionPausedFlag(borrowed, LIQUIDATE());
    liquidateBorrowAllowed@withrevert(e, borrowed, collateral, liquidator, borrower, repay);
    assert p => lastReverted;
}

/// Zero-burn guard, Comptroller side: `redeemVerify` reverts when vTokens burned is 0 but underlying paid is not
/// (`PolicyFacet.sol:99`). With `redeemUnderlyingReportsBurnToVerify` (VTokenReverts.spec), a redeem never pays out
/// for 0 vTokens.
rule redeemVerifyRejectsZeroBurn(env e, address vToken, address redeemer, uint256 amount, uint256 tokens) {
    redeemVerify@withrevert(e, vToken, redeemer, amount, tokens);
    assert tokens == 0 && amount > 0 => lastReverted;
}

rule redeemVerifySatisfy(env e, address vToken, address redeemer, uint256 amount, uint256 tokens) {
    redeemVerify@withrevert(e, vToken, redeemer, amount, tokens);
    satisfy !lastReverted && amount > 0;
}
