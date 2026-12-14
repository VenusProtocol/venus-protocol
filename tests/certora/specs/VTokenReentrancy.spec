import "VTokenSetup.spec";

/*
 * Step 3, item 10: SP-22 for the VToken.
 *
 * Part 2 (a call back cannot change a value the outer call read and will write back) has no call back to test in
 * the VToken: ProtocolShareReserve's `updateAssetsState` never calls the market (protocol-reserve
 * ProtocolShareReserve.sol:322), the token models make no call backs (plan SP-18), Prime and the reward logic run
 * inside the Comptroller hooks and only read VToken views (see VTokenSetup.spec), and the flash loan receiver call
 * back runs in the Comptroller and is not proved here or in the flash loan specs.
 */

/// SP-22, part 1: while a guarded entry point runs (`_notEntered` is false), every guarded entry point reverts
rule guardedEntryCannotBeReentered(env e, method f, calldataarg args) filtered { f -> isGuarded(f) } {
    require !notEntered();
    f@withrevert(e, args);
    assert lastReverted;
}

/// Vacuity: the same calls succeed when no guarded call is running
rule guardedEntrySatisfy(env e, method f, calldataarg args) filtered { f -> isGuarded(f) } {
    require notEntered();
    f@withrevert(e, args);
    satisfy !lastReverted;
}
