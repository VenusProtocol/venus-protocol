/*
 * Step 5, item 1: SP-33 for `VBep20Delegator`. `implementation` is linked to `EchoDelegate`, whose every function
 * returns a value derived from its own full calldata. So a wrapper passes only if it sends its own selector and
 * arguments to the implementation and returns the result unchanged: it must equal what `EchoDelegate` returns for
 * the same call made directly. Excluded by the plan: `_setImplementation`, `delegateToImplementation`,
 * `delegateToViewImplementation` and the storage getters.
 * Step 5, item 2: INV-22 for the delegator (`implementation` changes only through `_setImplementation` by the admin).
 */

using EchoDelegate as echo;

methods {
    function implementation() external returns (address) envfree;
    function admin() external returns (address) envfree;
    // The fallback and `delegateToImplementation` delegatecall data the Prover cannot decode. The implementation
    // is `EchoDelegate`: its functions write no storage and any other selector reverts, so running one of its
    // functions or changing nothing covers every real outcome (instead of AUTO havocing the delegator's storage).
    unresolved external in VBep20Delegator._ => DISPATCH [echo._] default NONDET;
}

/// SP-33: `mint` forwards its own selector and arguments and returns the result unchanged
rule forwards_mint(env e, uint256 a0) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = mint(e, a0);
    uint256 direct = echo.mint(e, a0);
    assert viaDelegator == direct;
}

/// SP-33: `mintBehalf` forwards its own selector and arguments and returns the result unchanged
rule forwards_mintBehalf(env e, address a0, uint256 a1) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = mintBehalf(e, a0, a1);
    uint256 direct = echo.mintBehalf(e, a0, a1);
    assert viaDelegator == direct;
}

/// SP-33: `redeem` forwards its own selector and arguments and returns the result unchanged
rule forwards_redeem(env e, uint256 a0) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = redeem(e, a0);
    uint256 direct = echo.redeem(e, a0);
    assert viaDelegator == direct;
}

/// SP-33: `redeemUnderlying` forwards its own selector and arguments and returns the result unchanged
rule forwards_redeemUnderlying(env e, uint256 a0) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = redeemUnderlying(e, a0);
    uint256 direct = echo.redeemUnderlying(e, a0);
    assert viaDelegator == direct;
}

/// SP-33: `borrow` forwards its own selector and arguments and returns the result unchanged
rule forwards_borrow(env e, uint256 a0) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = borrow(e, a0);
    uint256 direct = echo.borrow(e, a0);
    assert viaDelegator == direct;
}

/// SP-33: `repayBorrow` forwards its own selector and arguments and returns the result unchanged
rule forwards_repayBorrow(env e, uint256 a0) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = repayBorrow(e, a0);
    uint256 direct = echo.repayBorrow(e, a0);
    assert viaDelegator == direct;
}

/// SP-33: `repayBorrowBehalf` forwards its own selector and arguments and returns the result unchanged
rule forwards_repayBorrowBehalf(env e, address a0, uint256 a1) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = repayBorrowBehalf(e, a0, a1);
    uint256 direct = echo.repayBorrowBehalf(e, a0, a1);
    assert viaDelegator == direct;
}

/// SP-33: `liquidateBorrow` forwards its own selector and arguments and returns the result unchanged
rule forwards_liquidateBorrow(env e, address a0, uint256 a1, address a2) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = liquidateBorrow(e, a0, a1, a2);
    uint256 direct = echo.liquidateBorrow(e, a0, a1, a2);
    assert viaDelegator == direct;
}

/// SP-33: `transfer` forwards its own selector and arguments and returns the result unchanged
rule forwards_transfer(env e, address a0, uint256 a1) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    bool viaDelegator = transfer(e, a0, a1);
    bool direct = echo.transfer(e, a0, a1);
    assert viaDelegator == direct;
}

/// SP-33: `transferFrom` forwards its own selector and arguments and returns the result unchanged
rule forwards_transferFrom(env e, address a0, address a1, uint256 a2) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    bool viaDelegator = transferFrom(e, a0, a1, a2);
    bool direct = echo.transferFrom(e, a0, a1, a2);
    assert viaDelegator == direct;
}

/// SP-33: `approve` forwards its own selector and arguments and returns the result unchanged
rule forwards_approve(env e, address a0, uint256 a1) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    bool viaDelegator = approve(e, a0, a1);
    bool direct = echo.approve(e, a0, a1);
    assert viaDelegator == direct;
}

/// SP-33: `balanceOfUnderlying` forwards its own selector and arguments and returns the result unchanged
rule forwards_balanceOfUnderlying(env e, address a0) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = balanceOfUnderlying(e, a0);
    uint256 direct = echo.balanceOfUnderlying(e, a0);
    assert viaDelegator == direct;
}

/// SP-33: `totalBorrowsCurrent` forwards its own selector and arguments and returns the result unchanged
rule forwards_totalBorrowsCurrent(env e) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = totalBorrowsCurrent(e);
    uint256 direct = echo.totalBorrowsCurrent(e);
    assert viaDelegator == direct;
}

/// SP-33: `borrowBalanceCurrent` forwards its own selector and arguments and returns the result unchanged
rule forwards_borrowBalanceCurrent(env e, address a0) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = borrowBalanceCurrent(e, a0);
    uint256 direct = echo.borrowBalanceCurrent(e, a0);
    assert viaDelegator == direct;
}

/// SP-33: `seize` forwards its own selector and arguments and returns the result unchanged
rule forwards_seize(env e, address a0, address a1, uint256 a2) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = seize(e, a0, a1, a2);
    uint256 direct = echo.seize(e, a0, a1, a2);
    assert viaDelegator == direct;
}

/// SP-33: `_setPendingAdmin` forwards its own selector and arguments and returns the result unchanged
rule forwards__setPendingAdmin(env e, address a0) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = _setPendingAdmin(e, a0);
    uint256 direct = echo._setPendingAdmin(e, a0);
    assert viaDelegator == direct;
}

/// SP-33: `_setReserveFactor` forwards its own selector and arguments and returns the result unchanged
rule forwards__setReserveFactor(env e, uint256 a0) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = _setReserveFactor(e, a0);
    uint256 direct = echo._setReserveFactor(e, a0);
    assert viaDelegator == direct;
}

/// SP-33: `_acceptAdmin` forwards its own selector and arguments and returns the result unchanged
rule forwards__acceptAdmin(env e) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = _acceptAdmin(e);
    uint256 direct = echo._acceptAdmin(e);
    assert viaDelegator == direct;
}

/// SP-33: `_addReserves` forwards its own selector and arguments and returns the result unchanged
rule forwards__addReserves(env e, uint256 a0) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = _addReserves(e, a0);
    uint256 direct = echo._addReserves(e, a0);
    assert viaDelegator == direct;
}

/// SP-33: `_reduceReserves` forwards its own selector and arguments and returns the result unchanged
rule forwards__reduceReserves(env e, uint256 a0) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = _reduceReserves(e, a0);
    uint256 direct = echo._reduceReserves(e, a0);
    assert viaDelegator == direct;
}

/// SP-33: `getCash` forwards its own selector and arguments and returns the result unchanged
rule forwards_getCash(env e) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = getCash(e);
    uint256 direct = echo.getCash(e);
    assert viaDelegator == direct;
}

/// SP-33: `allowance` forwards its own selector and arguments and returns the result unchanged
rule forwards_allowance(env e, address a0, address a1) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = allowance(e, a0, a1);
    uint256 direct = echo.allowance(e, a0, a1);
    assert viaDelegator == direct;
}

/// SP-33: `balanceOf` forwards its own selector and arguments and returns the result unchanged
rule forwards_balanceOf(env e, address a0) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = balanceOf(e, a0);
    uint256 direct = echo.balanceOf(e, a0);
    assert viaDelegator == direct;
}

/// SP-33: `getAccountSnapshot` forwards its own selector and arguments and returns the result unchanged
rule forwards_getAccountSnapshot(env e, address a0) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;

    uint256 d0; uint256 d1; uint256 d2; uint256 d3;
    d0, d1, d2, d3 = getAccountSnapshot(e, a0);
    uint256 x0; uint256 x1; uint256 x2; uint256 x3;
    x0, x1, x2, x3 = echo.getAccountSnapshot(e, a0);
    assert d0 == x0 && d1 == x1 && d2 == x2 && d3 == x3;
}

/// SP-33: `borrowRatePerBlock` forwards its own selector and arguments and returns the result unchanged
rule forwards_borrowRatePerBlock(env e) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = borrowRatePerBlock(e);
    uint256 direct = echo.borrowRatePerBlock(e);
    assert viaDelegator == direct;
}

/// SP-33: `supplyRatePerBlock` forwards its own selector and arguments and returns the result unchanged
rule forwards_supplyRatePerBlock(env e) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = supplyRatePerBlock(e);
    uint256 direct = echo.supplyRatePerBlock(e);
    assert viaDelegator == direct;
}

/// SP-33: `exchangeRateCurrent` forwards its own selector and arguments and returns the result unchanged
rule forwards_exchangeRateCurrent(env e) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = exchangeRateCurrent(e);
    uint256 direct = echo.exchangeRateCurrent(e);
    assert viaDelegator == direct;
}

/// SP-33: `accrueInterest` forwards its own selector and arguments and returns the result unchanged
rule forwards_accrueInterest(env e) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = accrueInterest(e);
    uint256 direct = echo.accrueInterest(e);
    assert viaDelegator == direct;
}

/// SP-33: `_setComptroller` forwards its own selector and arguments and returns the result unchanged
rule forwards__setComptroller(env e, address a0) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = _setComptroller(e, a0);
    uint256 direct = echo._setComptroller(e, a0);
    assert viaDelegator == direct;
}

/// SP-33: `_setInterestRateModel` forwards its own selector and arguments and returns the result unchanged
rule forwards__setInterestRateModel(env e, address a0) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = _setInterestRateModel(e, a0);
    uint256 direct = echo._setInterestRateModel(e, a0);
    assert viaDelegator == direct;
}

/// SP-33: `borrowBalanceStored` forwards its own selector and arguments and returns the result unchanged
rule forwards_borrowBalanceStored(env e, address a0) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = borrowBalanceStored(e, a0);
    uint256 direct = echo.borrowBalanceStored(e, a0);
    assert viaDelegator == direct;
}

/// SP-33: `exchangeRateStored` forwards its own selector and arguments and returns the result unchanged
rule forwards_exchangeRateStored(env e) {
    // Safe: the wrappers are not payable, so a call with value reverts before forwarding
    require e.msg.value == 0;
    uint256 viaDelegator = exchangeRateStored(e);
    uint256 direct = echo.exchangeRateStored(e);
    assert viaDelegator == direct;
}

/// Vacuity for the forwarding rules: a forwarded call returns
rule forwardsSatisfy(env e, uint256 a) {
    require e.msg.value == 0;
    uint256 r = mint(e, a);
    satisfy r != 0;
}

/// INV-22 (delegator) and Step 5 item 2: `implementation` changes only through `_setImplementation`, called by the admin
rule implementationChangesOnlyByAdmin(env e, method f, calldataarg args) filtered { f -> !f.isView } {
    address impl0 = implementation();
    address admin0 = admin();
    f(e, args);
    assert implementation() != impl0 =>
        f.selector == sig:_setImplementation(address, bool, bytes).selector && e.msg.sender == admin0;
}

rule implementationChangesSatisfy(env e, address impl, bool allowResign, bytes data) {
    address impl0 = implementation();
    _setImplementation(e, impl, allowResign, data);
    satisfy implementation() != impl0;
}

/// Step 5 item 2: `_setImplementation` runs only for the admin
rule setImplementationOnlyAdmin(env e, address impl, bool allowResign, bytes data) {
    address admin0 = admin();
    _setImplementation@withrevert(e, impl, allowResign, data);
    assert !lastReverted => e.msg.sender == admin0;
}
