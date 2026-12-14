import "VTokenSetup.spec";

/*
 * Exact amounts: what borrow, repay, redeem and accrual write to the borrower's debt, the market totals and cash.
 * INV-4 (account debt follows the market), INV-14 (accrual), SP-17 (redeem pays what the vTokens are worth).
 *
 * Start state: a market already accrued in this block (`accrualBlockNumber == block.number`), so the call's own
 * accrual is a no-op (`VToken.sol:577`) and the change below is the action alone. `accrueInterestExact` covers the
 * accrual itself.
 */

/// The market never calls itself with a state-changing function
function requireOutsideCaller(env e) {
    require e.msg.sender != currentContract;
}

/// Backed by `interestIndexValid` (VTokenAccounting.spec, VTokenAccounting_index.conf)
function requireValidIndex(address a) {
    require borrowPrincipalOf(a) != 0 => (borrowInterestIndexOf(a) != 0 && borrowInterestIndexOf(a) <= borrowIndex());
}

function requireFresh(env e) {
    requireOutsideCaller(e);
    requireInitialized();
    require accrualBlockNumber() == e.block.number;
}

/* ---------- borrow ---------- */

/// `borrow` and `borrowBehalf` add exactly the amount to the borrower's debt and to total borrows, pay exactly the
/// amount out of cash, and leave every other account's debt unchanged
rule borrowExact(env e, address borrower, uint256 amount, bool behalf, address other) {
    requireFresh(e);
    if (!behalf) {
        require borrower == e.msg.sender;
    }
    require other != borrower;
    requireValidIndex(borrower);
    mathint debt0 = borrowBalanceStored(e, borrower);
    mathint borrows0 = totalBorrows();
    mathint cash0 = internalCash();
    uint256 otherPrincipal0 = borrowPrincipalOf(other);
    uint256 otherIndex0 = borrowInterestIndexOf(other);

    uint256 err;
    if (behalf) {
        err = borrowBehalf(e, borrower, amount);
    } else {
        err = borrow(e, amount);
    }

    assert err == 0 => to_mathint(borrowPrincipalOf(borrower)) == debt0 + amount;
    assert err == 0 => borrowInterestIndexOf(borrower) == borrowIndex();
    assert err == 0 => to_mathint(totalBorrows()) == borrows0 + amount;
    assert err == 0 => cash0 - internalCash() == to_mathint(amount);
    assert borrowPrincipalOf(other) == otherPrincipal0 && borrowInterestIndexOf(other) == otherIndex0;
}

rule borrowExactSatisfy(env e, address borrower, uint256 amount, bool behalf) {
    requireFresh(e);
    if (!behalf) {
        require borrower == e.msg.sender;
    }
    requireValidIndex(borrower);
    mathint debt0 = borrowBalanceStored(e, borrower);
    uint256 err;
    if (behalf) {
        err = borrowBehalf(e, borrower, amount);
    } else {
        err = borrow(e, amount);
    }
    satisfy err == 0 && amount > 0 && debt0 > 0 && (behalf => borrower != e.msg.sender);
}

/* ---------- repay ---------- */

/// `repayBorrow` and `repayBorrowBehalf` take the smaller of the amount and the debt, and lower the borrower's debt
/// and total borrows by exactly what the market received; every other account's debt is unchanged
rule repayExact(env e, address borrower, uint256 amount, bool behalf, address other) {
    requireFresh(e);
    if (!behalf) {
        require borrower == e.msg.sender;
    }
    require other != borrower;
    requireValidIndex(borrower);
    mathint debt0 = borrowBalanceStored(e, borrower);
    mathint borrows0 = totalBorrows();
    mathint cash0 = internalCash();
    uint256 otherPrincipal0 = borrowPrincipalOf(other);
    uint256 otherIndex0 = borrowInterestIndexOf(other);

    uint256 err;
    if (behalf) {
        err = repayBorrowBehalf(e, borrower, amount);
    } else {
        err = repayBorrow(e, amount);
    }

    mathint received = internalCash() - cash0;
    mathint due = to_mathint(amount) < debt0 ? to_mathint(amount) : debt0;
    assert err == 0 => received == due;
    assert err == 0 => to_mathint(borrowPrincipalOf(borrower)) == debt0 - received;
    assert err == 0 => borrowInterestIndexOf(borrower) == borrowIndex();
    assert err == 0 => borrows0 - totalBorrows() == received;
    assert borrowPrincipalOf(other) == otherPrincipal0 && borrowInterestIndexOf(other) == otherIndex0;
}

rule repayExactSatisfy(env e, address borrower, uint256 amount, bool behalf) {
    requireFresh(e);
    if (!behalf) {
        require borrower == e.msg.sender;
    }
    requireValidIndex(borrower);
    mathint debt0 = borrowBalanceStored(e, borrower);
    uint256 err;
    if (behalf) {
        err = repayBorrowBehalf(e, borrower, amount);
    } else {
        err = repayBorrow(e, amount);
    }
    satisfy err == 0 && to_mathint(amount) < debt0 && amount > 0 && (behalf => borrower != e.msg.sender);
}

/* ---------- redeem ---------- */

/// `redeem` and `redeemBehalf` burn exactly the vTokens asked and pay out those vTokens at the stored rate, rounded
/// down (treasury fee included); every other account's vTokens are unchanged
rule redeemExact(env e, address redeemer, uint256 tokens, bool behalf, address other) {
    requireFresh(e);
    if (!behalf) {
        require redeemer == e.msg.sender;
    }
    require other != redeemer;
    uint256 rate = exchangeRateStored();
    mathint tokens0 = accountTokensOf(redeemer);
    mathint supply0 = totalSupply();
    mathint cash0 = internalCash();
    uint256 otherTokens0 = accountTokensOf(other);

    uint256 err;
    if (behalf) {
        err = redeemBehalf(e, redeemer, tokens);
    } else {
        err = redeem(e, tokens);
    }

    assert err == 0 => tokens0 - accountTokensOf(redeemer) == to_mathint(tokens);
    assert err == 0 => supply0 - totalSupply() == to_mathint(tokens);
    assert err == 0 => cash0 - internalCash() == rate * tokens / 10^18;
    assert accountTokensOf(other) == otherTokens0;
}

rule redeemExactSatisfy(env e, address redeemer, uint256 tokens, bool behalf) {
    requireFresh(e);
    if (!behalf) {
        require redeemer == e.msg.sender;
    }
    uint256 err;
    if (behalf) {
        err = redeemBehalf(e, redeemer, tokens);
    } else {
        err = redeem(e, tokens);
    }
    satisfy err == 0 && tokens > 0 && (behalf => redeemer != e.msg.sender);
}

/// `redeemUnderlying` and `redeemUnderlyingBehalf` pay out exactly the amount (treasury fee included) and burn
/// amount * 1e18 / rate vTokens, rounded down (`VToken.sol:1150`); every other account's vTokens are unchanged
rule redeemUnderlyingExact(env e, address redeemer, uint256 amount, bool behalf, address other) {
    requireFresh(e);
    if (!behalf) {
        require redeemer == e.msg.sender;
    }
    require other != redeemer;
    uint256 rate = exchangeRateStored();
    mathint tokens0 = accountTokensOf(redeemer);
    mathint supply0 = totalSupply();
    mathint cash0 = internalCash();
    uint256 otherTokens0 = accountTokensOf(other);

    uint256 err;
    if (behalf) {
        err = redeemUnderlyingBehalf(e, redeemer, amount);
    } else {
        err = redeemUnderlying(e, amount);
    }

    mathint burned = tokens0 - accountTokensOf(redeemer);
    assert err == 0 => burned == amount * 10^18 / rate;
    assert err == 0 => supply0 - totalSupply() == burned;
    assert err == 0 => cash0 - internalCash() == to_mathint(amount);
    assert accountTokensOf(other) == otherTokens0;
}

rule redeemUnderlyingExactSatisfy(env e, address redeemer, uint256 amount, bool behalf) {
    requireFresh(e);
    if (!behalf) {
        require redeemer == e.msg.sender;
    }
    uint256 err;
    if (behalf) {
        err = redeemUnderlyingBehalf(e, redeemer, amount);
    } else {
        err = redeemUnderlying(e, amount);
    }
    satisfy err == 0 && amount > 0 && (behalf => redeemer != e.msg.sender);
}

/* ---------- accrual ---------- */

/// `accrueInterest` over d blocks at rate r: interest = r * d * borrows / 1e18 is added to total borrows, its
/// reserve-factor share to reserves, and the index grows by r * d * index / 1e18 (`VToken.sol:610-654`). When the
/// reduce interval has passed, reserves up to the cash held go to ProtocolShareReserve (`VToken.sol:674-683`).
rule accrueInterestExact(env e) {
    requireOutsideCaller(e);
    uint256 block0 = accrualBlockNumber();
    require block0 < e.block.number;
    uint256 cash0 = internalCash();
    uint256 borrows0 = totalBorrows();
    uint256 reserves0 = totalReserves();
    uint256 index0 = borrowIndex();
    uint256 rf = reserveFactorMantissa();
    uint256 reduceBlock0 = reduceReservesBlockNumber();
    uint256 reduceDelta = reduceReservesBlockDelta();
    mathint rate = borrowRateG(cashWithFlashLoan(), borrows0, reserves0);

    uint256 err = accrueInterest(e);

    mathint factor = rate * (e.block.number - block0);
    mathint interest = factor * borrows0 / 10^18;
    mathint accrued = rf * interest / 10^18 + reserves0;
    mathint sent = cash0 - internalCash();
    mathint cap = accrued < to_mathint(cash0) ? accrued : to_mathint(cash0);
    bool reduces = e.block.number - reduceBlock0 >= to_mathint(reduceDelta);
    assert err == 0 => accrualBlockNumber() == e.block.number;
    assert err == 0 => to_mathint(totalBorrows()) == borrows0 + interest;
    assert err == 0 => to_mathint(borrowIndex()) == index0 + factor * index0 / 10^18;
    assert err == 0 => to_mathint(totalReserves()) == accrued - sent;
    assert err == 0 => sent == (reduces ? cap : 0);
}

rule accrueInterestExactSatisfy(env e) {
    uint256 block0 = accrualBlockNumber();
    require block0 < e.block.number;
    uint256 borrows0 = totalBorrows();
    uint256 index0 = borrowIndex();
    uint256 err = accrueInterest(e);
    satisfy err == 0 && totalBorrows() > borrows0 && borrowIndex() > index0;
}
