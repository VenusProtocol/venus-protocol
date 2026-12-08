import "VTokenSetup.spec";

/*
 * Step 3, item 11: the access control part of SP-20 for the VToken admin functions.
 * A setter that returns an error code instead of reverting counts as a rejection when no state changes.
 * The Access Control Manager summary ignores the signature string. The six strings at VToken.sol:215, 251, 346, 458,
 * 482 and 721 were checked by hand against their function signatures.
 */

/// SP-20 (VToken): every admin value changes only when the caller holds the role its setter checks.
/// Roles: admin (`ensureAdmin`), pending admin (`_acceptAdmin`), Access Control Manager (`ensureAllowed`).
rule adminValuesChangeOnlyByAuthorizedCaller(env e, method f, calldataarg args) filtered {
    f -> !f.isView && f.contract == currentContract
} {

    address sender = e.msg.sender;
    address admin0 = admin();
    address pending0 = pendingAdmin();
    bool isAdmin = sender == admin0;
    bool acl = aclAllowedG(sender);

    address comptroller0 = comptroller();
    address model0 = interestRateModel();
    uint256 reserveFactor0 = reserveFactorMantissa();
    address acm0 = accessControlManager();
    uint256 delta0 = reduceReservesBlockDelta();
    address psr0 = protocolShareReserve();
    bool flashEnabled0 = isFlashLoanEnabled();
    uint256 flashFee0 = flashLoanFeeMantissa();
    uint256 flashShare0 = flashLoanProtocolShareMantissa();
    address impl0 = implementation();
    address underlying0 = underlying();
    uint256 initialRate0 = initialExchangeRate();

    f(e, args);

    assert admin() != admin0 => sender == pending0;
    assert pendingAdmin() != pending0 => isAdmin || sender == pending0;
    assert comptroller() != comptroller0 => isAdmin;
    // `initialize` (admin) or `_setInterestRateModel` (Access Control Manager)
    assert interestRateModel() != model0 => isAdmin || acl;
    assert reserveFactorMantissa() != reserveFactor0 => acl;
    assert accessControlManager() != acm0 => isAdmin;
    assert reduceReservesBlockDelta() != delta0 => acl;
    assert protocolShareReserve() != psr0 => isAdmin;
    assert isFlashLoanEnabled() != flashEnabled0 => acl;
    assert flashLoanFeeMantissa() != flashFee0 => acl;
    assert flashLoanProtocolShareMantissa() != flashShare0 => acl;
    // Only the delegator writes `implementation`; the delegate's `_becomeImplementation` never does
    assert implementation() == impl0;
    // `initialize` only (admin)
    assert underlying() != underlying0 => isAdmin;
    assert initialExchangeRate() != initialRate0 => isAdmin;
}

/// Vacuity: an authorized caller does change an admin value
rule adminValuesChangeSatisfy(env e, uint256 newFactor) {
    uint256 reserveFactor0 = reserveFactorMantissa();
    _setReserveFactor(e, newFactor);
    satisfy reserveFactorMantissa() != reserveFactor0;
}

/// SP-20 (VToken): the three flash loan functions run only for the Comptroller (`msg.sender == comptroller`)
rule flashLoanFunctionsOnlyComptroller(env e, method f, calldataarg args) filtered {
    f -> f.selector == sig:transferOutUnderlyingFlashLoan(address, uint256).selector ||
         f.selector == sig:transferInUnderlyingFlashLoan(address, uint256, uint256, uint256).selector ||
         f.selector == sig:flashLoanDebtPosition(address, uint256).selector
} {
    // Read before the call: a call back inside the call may change `comptroller`
    address comptroller0 = comptroller();
    f@withrevert(e, args);
    assert !lastReverted => e.msg.sender == comptroller0;
}

rule flashLoanFunctionsSatisfy(env e, method f, calldataarg args) filtered {
    f -> f.selector == sig:transferOutUnderlyingFlashLoan(address, uint256).selector ||
         f.selector == sig:transferInUnderlyingFlashLoan(address, uint256, uint256, uint256).selector ||
         f.selector == sig:flashLoanDebtPosition(address, uint256).selector
} {
    f@withrevert(e, args);
    satisfy !lastReverted;
}

/// SP-20 (VToken): `sweepTokenAndSync`, `_becomeImplementation` and `_resignImplementation` run only for the admin
rule adminOnlyFunctions(env e, method f, calldataarg args) filtered {
    f -> f.selector == sig:sweepTokenAndSync(uint256).selector ||
         f.selector == sig:_becomeImplementation(bytes).selector ||
         f.selector == sig:_resignImplementation().selector
} {
    address admin0 = admin();
    f@withrevert(e, args);
    assert !lastReverted => e.msg.sender == admin0;
}

rule adminOnlyFunctionsSatisfy(env e, method f, calldataarg args) filtered {
    f -> f.selector == sig:sweepTokenAndSync(uint256).selector ||
         f.selector == sig:_becomeImplementation(bytes).selector ||
         f.selector == sig:_resignImplementation().selector
} {
    f@withrevert(e, args);
    satisfy !lastReverted;
}

/// SP-20 (VToken): `_reduceReserves` runs only for a caller the Access Control Manager allows (`VToken.sol:251`)
rule reduceReservesOnlyAllowed(env e, uint256 amount) {
    bool acl = aclAllowedG(e.msg.sender);
    _reduceReserves@withrevert(e, amount);
    assert !lastReverted => acl;
}

rule reduceReservesSatisfy(env e, uint256 amount) {
    _reduceReserves@withrevert(e, amount);
    satisfy !lastReverted;
}
