from pathlib import Path
from yubi_audit.pipeline import FullAuditor
from yubi_audit.generator import generate_call

ROOT = Path(__file__).resolve().parents[2]

def test_soft_violation_detected():
    # This will trigger the ML model to train once
    auditor = FullAuditor.from_policy_dir(ROOT / "policies")
    
    # 1. Clean call should pass
    clean = generate_call(50, 0, None)
    verdict_clean = auditor.audit(clean)
    assert verdict_clean.passed, f"Clean call flagged: {verdict_clean.violations}"
    
    # 2. Soft violation (S1 = threats) should fail
    bad = generate_call(50, 0, "S1") 
    verdict_bad = auditor.audit(bad)
    
    assert not verdict_bad.passed, "Threat not detected!"
    assert any(v.source == "ml" for v in verdict_bad.violations)
    assert verdict_bad.violations[0].score >= 0.65