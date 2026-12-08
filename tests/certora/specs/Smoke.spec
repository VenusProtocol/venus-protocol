import "VTokenSetup.spec";

/*
 * Step 0, item 9: one rule that must pass and one that must fail, so CI shows the pipeline reports both.
 */

/// Must pass: `approve` stores exactly the amount for that owner and spender
rule smokeMustPass(env e, address spender, uint256 amount) {
    approve(e, spender, amount);
    assert allowance(e.msg.sender, spender) == amount;
}

/// Must pass: a real approve call is reachable (vacuity check for the rule above)
rule smokeMustPassSatisfy(env e, address spender, uint256 amount) {
    approve(e, spender, amount);
    satisfy amount > 0 && allowance(e.msg.sender, spender) == amount;
}

/// Must FAIL: claims `approve` never changes an allowance, which is false for any nonzero change
rule smokeMustFail(env e, address spender, uint256 amount) {
    uint256 before = allowance(e.msg.sender, spender);
    approve(e, spender, amount);
    assert allowance(e.msg.sender, spender) == before;
}
