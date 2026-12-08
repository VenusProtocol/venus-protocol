import "VTokenSetup.spec";

/*
 * Step 4: VBep20 wrapper and internal cash. INV-15, INV-16, SP-18, SP-34 (VBep20 part), and items 4.1, 4.2, 4.5.
 * Run once under each of the five token models (one conf per model). The spec names no token: it reads the real
 * balance through the harness, so the same rules run under every model.
 */

/// The market never calls itself with a state-changing function, so `msg.sender` is never the market. Its only
/// external self-calls are `accrueInterest` and views.
function requireOutsideCaller(env e) {
    require e.msg.sender != currentContract;
}

/* ---------- INV-15 ---------- */

/// INV-15: `internalCash <= underlying.balanceOf(vToken)` for any token whose balance changes only through
/// transfers that never take more than the stated amount from the sender (all five models)
invariant internalCashAtMostBalance()
    internalCash() <= underlyingBalance()
    {
        preserved with (env e) {
            requireOutsideCaller(e);
            // Safe: live markets are initialized in the VBep20Delegator constructor, so `initialize`, the only
            // function that changes `underlying`, always reverts on them (see `requireInitialized`)
            requireInitialized();
            // Safe: the market never calls `approve` on its underlying (no approve in VBep20.sol or VToken.sol), so
            // no spender can move the market's tokens with `transferFrom`
            require underlyingAllowanceTo(e.msg.sender) == 0;
        }
        // `initialize` runs only on an uninitialized market (`VToken.sol:528`), so the initialized assumption would
        // make it vacuous. Safe: an uninitialized market is never listed, so the real Comptroller rejects every
        // action on it and it holds no counted cash.
        preserved initialize(address u, address c, address m, uint256 r, string n, string sym, uint8 d) with (env e) {
            require internalCash() == 0;
        }
        preserved initialize(address c, address m, uint256 r, string n, string sym, uint8 d) with (env e) {
            require internalCash() == 0;
        }
    }

/// Vacuity for INV-15: the market holds a real balance and counts all of it
rule internalCashAtMostBalanceSatisfy(env e, uint256 amount) {
    requireOutsideCaller(e);
    uint256 err = mint(e, amount);
    satisfy err == 0 && internalCash() > 0 && internalCash() == underlyingBalance();
}

/* ---------- INV-16 ---------- */

/// INV-16: outside `sweepTokenAndSync`, `internalCash` moves only with the real token moves: `doTransferIn` adds
/// the measured balance change and `doTransferOut` subtracts the amount sent, which is also what leaves the
/// balance. So across any call the two change by the same amount.
rule internalCashMovesOnlyWithTransfers(env e, method f, calldataarg args) filtered {
    f -> !f.isView && f.contract == currentContract &&
         f.selector != sig:sweepTokenAndSync(uint256).selector &&
         f.selector != sig:transferOutUnderlyingFlashLoan(address, uint256).selector &&
         // `initialize` reverts on any initialized market (`VToken.sol:528`), which this rule assumes below
         f.selector != sig:initialize(address, address, address, uint256, string, string, uint8).selector &&
         f.selector != sig:initialize(address, address, uint256, string, string, uint8).selector
} {
    requireOutsideCaller(e);
    // Safe: the treasury is not the market. A transfer to the market itself subtracts the amount from
    // `internalCash` while the balance stays, which `transferOutToSelf` states separately.
    require treasuryAddressG != currentContract;
    // Safe: ProtocolShareReserve is not a market admin, so its call back cannot run `sweepTokenAndSync`, the
    // third allowed change (checked in `sweepSetsCashToBalance`).
    require admin() != psr;
    // Safe: see `requireInitialized` in VTokenSetup.spec; `initialize` would replace `underlying`
    requireInitialized();
    // Safe: the Comptroller is the Unitroller, never ProtocolShareReserve. Otherwise the reserve's call back from an
    // unguarded `accrueInterest` could run `transferOutUnderlyingFlashLoan` to the market.
    require comptroller() != psr;
    mathint cash0 = internalCash();
    mathint bal0 = underlyingBalance();

    f(e, args);

    assert internalCash() - cash0 == underlyingBalance() - bal0;
}

/// INV-16 for the flash loan transfer out, whose receiver is an argument: the same lockstep for any receiver
/// other than the market
rule flashLoanTransferOutMovesWithBalance(env e, address to, uint256 amount) {
    requireOutsideCaller(e);
    // The receiver == market case is `transferOutToSelf`
    require to != currentContract;
    // Safe: ProtocolShareReserve is not a market admin, so its call back cannot run `sweepTokenAndSync`
    require admin() != psr;
    // Safe: the treasury is not the market (see `internalCashMovesOnlyWithTransfers`)
    require treasuryAddressG != currentContract;
    mathint cash0 = internalCash();
    mathint bal0 = underlyingBalance();
    // The inner accrual may also send reserves to ProtocolShareReserve; the exact amount holds when it is a no-op
    bool fresh = accrualBlockNumber() == e.block.number;

    transferOutUnderlyingFlashLoan(e, to, amount);

    assert internalCash() - cash0 == underlyingBalance() - bal0;
    assert fresh => cash0 - internalCash() == to_mathint(amount);
}

rule flashLoanTransferOutSatisfy(env e, address to, uint256 amount) {
    require to != currentContract;
    transferOutUnderlyingFlashLoan(e, to, amount);
    satisfy amount > 0;
}

/// INV-16, `doTransferOut` to the market itself: `internalCash` still drops by exactly the amount sent
rule transferOutToSelf(env e, uint256 amount) {
    requireOutsideCaller(e);
    // Safe: a market already accrued in this block is a reachable start state. The inner `accrueInterest` is then a
    // no-op, so no reserve transfer and no call back runs; that path is covered by
    // `internalCashMovesOnlyWithTransfers` (f = accrueInterest).
    require accrualBlockNumber() == e.block.number;
    mathint cash0 = internalCash();

    transferOutUnderlyingFlashLoan(e, currentContract, amount);

    assert cash0 - internalCash() == to_mathint(amount);
}

rule transferOutToSelfSatisfy(env e, uint256 amount) {
    transferOutUnderlyingFlashLoan(e, currentContract, amount);
    satisfy amount > 0;
}

/// Vacuity for INV-16: a call that moves cash (a mint)
rule internalCashMovesSatisfy(env e, uint256 amount) {
    requireOutsideCaller(e);
    mathint cash0 = internalCash();
    mint(e, amount);
    satisfy internalCash() != cash0;
}

/* ---------- 4.5 ---------- */

/// Step 4.5 (with INV-16): `sweepTokenAndSync` runs only for the admin, and afterwards `internalCash` equals the
/// real balance
rule sweepSetsCashToBalance(env e, uint256 amount) {
    address admin0 = admin();
    sweepTokenAndSync@withrevert(e, amount);
    bool reverted = lastReverted;
    assert !reverted => e.msg.sender == admin0;
    assert !reverted => internalCash() == underlyingBalance();
}

/// Vacuity for `sweepSetsCashToBalance`: a passing case is reachable
rule sweepSetsCashToBalanceSatisfy(env e, uint256 amount) {
    address admin0 = admin();
    sweepTokenAndSync@withrevert(e, amount);
    bool reverted = lastReverted;
    satisfy !reverted && amount > 0;
}

/* ---------- 4.1 ---------- */

/// Step 4.1: `doTransferIn` credits the measured balance change, and `repayBorrow` uses that value: borrows fall
/// by exactly what cash rose by
rule repayUsesReceivedAmount(env e, uint256 amount) {
    requireOutsideCaller(e);
    // Safe: the start state is any storage, and a market already accrued in this block is one of them. The call's
    // own accrual is then a no-op (`VToken.sol:577`), so no reserve transfer or call back runs inside it.
    require accrualBlockNumber() == e.block.number;
    mathint cash0 = internalCash();
    mathint bal0 = underlyingBalance();
    mathint borrows0 = totalBorrows();

    uint256 err = repayBorrow(e, amount);

    assert err == 0 => internalCash() - cash0 == underlyingBalance() - bal0;
    assert err == 0 => borrows0 - totalBorrows() == internalCash() - cash0;
}

/// Vacuity for `repayUsesReceivedAmount`: a passing case is reachable
rule repayUsesReceivedAmountSatisfy(env e, uint256 amount) {
    requireOutsideCaller(e);
    // Safe: the start state is any storage, and a market already accrued in this block is one of them. The call's
    // own accrual is then a no-op (`VToken.sol:577`), so no reserve transfer or call back runs inside it.
    require accrualBlockNumber() == e.block.number;
    mathint cash0 = internalCash();
    mathint bal0 = underlyingBalance();
    mathint borrows0 = totalBorrows();

    uint256 err = repayBorrow(e, amount);

    satisfy err == 0 && amount > 0;
}

/// Step 4.1: `_addReserves` uses the received amount: reserves rise by what cash rose by
rule addReservesUsesReceivedAmount(env e, uint256 amount) {
    requireOutsideCaller(e);
    // Safe: the start state is any storage, and a market already accrued in this block is one of them. The call's
    // own accrual is then a no-op (`VToken.sol:577`), so no reserve transfer or call back runs inside it.
    require accrualBlockNumber() == e.block.number;
    mathint cash0 = internalCash();
    mathint bal0 = underlyingBalance();
    mathint reserves0 = totalReserves();

    uint256 err = _addReserves(e, amount);

    assert err == 0 => internalCash() - cash0 == underlyingBalance() - bal0;
    assert err == 0 => totalReserves() - reserves0 == internalCash() - cash0;
}

rule addReservesUsesReceivedAmountSatisfy(env e, uint256 amount) {
    requireOutsideCaller(e);
    // Safe: the start state is any storage, and a market already accrued in this block is one of them. The call's
    // own accrual is then a no-op (`VToken.sol:577`), so no reserve transfer or call back runs inside it.
    require accrualBlockNumber() == e.block.number;
    uint256 err = _addReserves(e, amount);
    satisfy err == 0 && amount > 0;
}

/// Step 4.1: `mint` uses the received amount: vTokens minted are the received amount divided by the exchange
/// rate, rounded down (`VToken.sol:928`)
rule mintUsesReceivedAmount(env e, uint256 amount) {
    requireOutsideCaller(e);
    // Safe: the start state is any storage, and a market already accrued in this block is one of them. The call's
    // own accrual is then a no-op (`VToken.sol:577`), so no reserve transfer or call back runs inside it.
    require accrualBlockNumber() == e.block.number;
    mathint cash0 = internalCash();
    mathint supply0 = totalSupply();
    uint256 rate = exchangeRateStored();

    uint256 err = mint(e, amount);

    mathint received = internalCash() - cash0;
    assert err == 0 => totalSupply() - supply0 == received * 10^18 / rate;
}

/// Vacuity for `mintUsesReceivedAmount`: a passing case is reachable
rule mintUsesReceivedAmountSatisfy(env e, uint256 amount) {
    requireOutsideCaller(e);
    // Safe: the start state is any storage, and a market already accrued in this block is one of them. The call's
    // own accrual is then a no-op (`VToken.sol:577`), so no reserve transfer or call back runs inside it.
    require accrualBlockNumber() == e.block.number;
    mathint cash0 = internalCash();
    mathint supply0 = totalSupply();
    uint256 rate = exchangeRateStored();

    uint256 err = mint(e, amount);

    mathint received = internalCash() - cash0;
    satisfy err == 0 && received > 0;
}

/// Step 4.1: `mintBehalf` (its own copy of the mint code, `mintBehalfFresh`) uses the received amount
rule mintBehalfUsesReceivedAmount(env e, address receiver, uint256 amount) {
    requireOutsideCaller(e);
    // Safe: the start state is any storage, and a market already accrued in this block is one of them. The call's
    // own accrual is then a no-op (`VToken.sol:577`), so no reserve transfer or call back runs inside it.
    require accrualBlockNumber() == e.block.number;
    mathint cash0 = internalCash();
    mathint supply0 = totalSupply();
    uint256 rate = exchangeRateStored();

    uint256 err = mintBehalf(e, receiver, amount);

    assert err == 0 => totalSupply() - supply0 == (internalCash() - cash0) * 10^18 / rate;
}

rule mintBehalfUsesReceivedAmountSatisfy(env e, address receiver, uint256 amount) {
    requireOutsideCaller(e);
    require accrualBlockNumber() == e.block.number;
    uint256 err = mintBehalf(e, receiver, amount);
    satisfy err == 0 && amount > 0 && receiver != e.msg.sender;
}

/// Step 4.1: the flash loan repayment uses the received amount: cash rises by what arrived minus the protocol
/// share sent on, and the received amount covers the fee
rule flashLoanRepayUsesReceivedAmount(
    env e, address from, uint256 repayment, uint256 totalFee, uint256 protocolFee
) {
    requireOutsideCaller(e);
    mathint cash0 = internalCash();

    uint256 received = transferInUnderlyingFlashLoan(e, from, repayment, totalFee, protocolFee);

    assert internalCash() - cash0 == received - protocolFee;
    assert received >= totalFee;
}

rule flashLoanRepayUsesReceivedAmountSatisfy(
    env e, address from, uint256 repayment, uint256 totalFee, uint256 protocolFee
) {
    require accrualBlockNumber() == e.block.number;
    uint256 received = transferInUnderlyingFlashLoan(e, from, repayment, totalFee, protocolFee);
    satisfy received > 0;
}

/* ---------- 4.2 ---------- */

/// Step 4.2: `doTransferOut` lowers `internalCash` by the amount, and the market's balance falls by exactly that
/// amount (`borrow` pays the full amount to the borrower)
rule borrowSendsExactAmount(env e, uint256 amount) {
    requireOutsideCaller(e);
    // Safe: the start state is any storage, and a market already accrued in this block is one of them. The call's
    // own accrual is then a no-op (`VToken.sol:577`), so no reserve transfer or call back runs inside it.
    require accrualBlockNumber() == e.block.number;
    mathint cash0 = internalCash();
    mathint bal0 = underlyingBalance();

    uint256 err = borrow(e, amount);

    assert err == 0 => cash0 - internalCash() == to_mathint(amount);
    assert err == 0 => bal0 - underlyingBalance() == to_mathint(amount);
}

/// Vacuity for `borrowSendsExactAmount`: a passing case is reachable
rule borrowSendsExactAmountSatisfy(env e, uint256 amount) {
    requireOutsideCaller(e);
    // Safe: the start state is any storage, and a market already accrued in this block is one of them. The call's
    // own accrual is then a no-op (`VToken.sol:577`), so no reserve transfer or call back runs inside it.
    require accrualBlockNumber() == e.block.number;
    mathint cash0 = internalCash();
    mathint bal0 = underlyingBalance();

    uint256 err = borrow(e, amount);

    satisfy err == 0 && amount > 0;
}

/* ---------- SP-18 ---------- */

/// SP-18: a direct token transfer to the market (any token call by anyone other than the market) changes
/// neither `internalCash`, nor the exchange rate, nor any account's liquidity inputs (vToken balance, borrow
/// balance, exchange rate)
rule donationChangesNothing(env e, method f, calldataarg args, address a) filtered {
    f -> f.contract != currentContract && f.contract != psr && !f.isView
} {
    uint256 cash0 = internalCash();
    uint256 rate0 = exchangeRateStored();
    uint256 tokens0 = accountTokensOf(a);
    uint256 debt0 = borrowBalanceStored(e, a);

    f(e, args);

    assert internalCash() == cash0;
    assert exchangeRateStored() == rate0;
    assert accountTokensOf(a) == tokens0 && borrowBalanceStored(e, a) == debt0;
}

/// Vacuity: a donation does raise the real balance. Only the token's two transfer functions move a balance;
/// `approve` is still checked by `donationChangesNothing`.
rule donationSatisfy(env e, method f, calldataarg args) filtered {
    f -> f.contract != currentContract && f.contract != psr &&
         // Same selectors as the market's own functions; `f.contract` already picks the token
         (f.selector == sig:transfer(address, uint256).selector ||
          f.selector == sig:transferFrom(address, address, uint256).selector)
} {
    requireOutsideCaller(e);
    uint256 bal0 = underlyingBalance();
    f(e, args);
    satisfy underlyingBalance() > bal0;
}

/* ---------- SP-34 ---------- */

/// SP-34 (VBep20 part): `borrowBehalf`, `redeemBehalf` and `redeemUnderlyingBehalf` succeed only when the
/// account approved the caller through `updateDelegate`
rule behalfNeedsApprovedDelegate(env e, method f, address account, uint256 amount) filtered {
    f -> f.selector == sig:borrowBehalf(address, uint256).selector ||
         f.selector == sig:redeemBehalf(address, uint256).selector ||
         f.selector == sig:redeemUnderlyingBehalf(address, uint256).selector
} {
    if (f.selector == sig:borrowBehalf(address, uint256).selector) {
        borrowBehalf@withrevert(e, account, amount);
    } else if (f.selector == sig:redeemBehalf(address, uint256).selector) {
        redeemBehalf@withrevert(e, account, amount);
    } else {
        redeemUnderlyingBehalf@withrevert(e, account, amount);
    }
    assert !lastReverted => approvedDelegateG(account, e.msg.sender);
}

rule behalfSatisfy(env e, method f, address account, uint256 amount) filtered {
    f -> f.selector == sig:borrowBehalf(address, uint256).selector ||
         f.selector == sig:redeemBehalf(address, uint256).selector ||
         f.selector == sig:redeemUnderlyingBehalf(address, uint256).selector
} {
    uint256 err;
    if (f.selector == sig:borrowBehalf(address, uint256).selector) {
        err = borrowBehalf(e, account, amount);
    } else if (f.selector == sig:redeemBehalf(address, uint256).selector) {
        err = redeemBehalf(e, account, amount);
    } else {
        err = redeemUnderlyingBehalf(e, account, amount);
    }
    satisfy err == 0 && amount > 0 && account != e.msg.sender;
}
