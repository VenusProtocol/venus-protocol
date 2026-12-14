/*
 * Step 2, item 3: `CheckpointView` forwards to the source the timestamp selects, and reverts whenever that source
 * reverts. Live markets read their rate model through a `CheckpointView` (plan section 1, "Rate models").
 * The rate bound itself (SP-32) is a Halmos row and is not in this spec.
 *
 * `DATA_SOURCE_1` is linked to `RateSourceA`, `DATA_SOURCE_2` to `RateSourceB`, and `RateCaller.model` to this
 * `CheckpointView` (see the conf).
 */

using RateSourceA as srcA;
using RateSourceB as srcB;
using RateCaller as caller;

methods {
    function DATA_SOURCE_1() external returns (address) envfree;
    function DATA_SOURCE_2() external returns (address) envfree;
    function CHECKPOINT_TIMESTAMP() external returns (uint256) envfree;
    function srcA.rateFor(uint256, uint256, uint256) external returns (uint256) envfree;
    function srcA.fails() external returns (bool) envfree;
    function srcB.rateFor(uint256, uint256, uint256) external returns (uint256) envfree;
    function srcB.fails() external returns (bool) envfree;

    // `CheckpointView` forwards raw calldata with `Address.functionStaticCall`, which the Prover cannot resolve on
    // its own. The target is the linked source, so route the call to the two sources' `getBorrowRate`.
    unresolved external in CheckpointView._ => DISPATCH [
        RateSourceA.getBorrowRate(uint256, uint256, uint256),
        RateSourceB.getBorrowRate(uint256, uint256, uint256)
    ] default NONDET;
}

/// Step 2.3 (part of SP-32): `currentDataSource` is source 1 strictly before the checkpoint and source 2 from it on
rule checkpointSelectsSourceByTimestamp(env e) {
    address current = currentDataSource(e);
    assert e.block.timestamp < CHECKPOINT_TIMESTAMP() => current == DATA_SOURCE_1();
    assert e.block.timestamp >= CHECKPOINT_TIMESTAMP() => current == DATA_SOURCE_2();
}

/// Step 2.3 (part of SP-32): a rate read through the view returns the selected source's rate for the same
/// `cash`, `borrows` and `reserves`, and reverts whenever the selected source reverts
rule checkpointForwardsToSelectedSource(env e, uint256 cash, uint256 borrows, uint256 reserves) {
    bool first = e.block.timestamp < CHECKPOINT_TIMESTAMP();
    uint256 expected = first ? srcA.rateFor(cash, borrows, reserves) : srcB.rateFor(cash, borrows, reserves);
    bool sourceFails = first ? srcA.fails() : srcB.fails();

    uint256 got = caller.borrowRate@withrevert(e, cash, borrows, reserves);
    bool reverted = lastReverted;

    assert !reverted => got == expected;
    assert sourceFails => reverted;
}

/// Vacuity: a read before the checkpoint that returns source 1's nonzero rate
rule checkpointForwardsSatisfy(env e, uint256 cash, uint256 borrows, uint256 reserves) {
    uint256 got = caller.borrowRate(e, cash, borrows, reserves);
    satisfy e.block.timestamp < CHECKPOINT_TIMESTAMP() && got == srcA.rateFor(cash, borrows, reserves) && got > 0;
}
