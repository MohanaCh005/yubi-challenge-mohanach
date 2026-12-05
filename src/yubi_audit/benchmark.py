"""Benchmark script for the Yubi Voice Agent Auditor."""
from __future__ import annotations

import time
from pathlib import Path
from rich.console import Console
from rich.table import Table

from .pipeline import FullAuditor
from .generator import generate_dataset
from .models import Severity

console = Console()

def run_benchmark():
    console.print("[bold cyan]Starting Auditor Benchmark (Out-of-Sample)[/bold cyan]")
    
    # 1. Load the auditor (this trains the ML model on the "train" split)
    root = Path(__file__).resolve().parents[2]
    console.print("Initializing Auditor and training ML model...")
    start_train = time.perf_counter()
    auditor = FullAuditor.from_policy_dir(root / "policies")
    train_time = time.perf_counter() - start_train
    console.print(f"Model initialized in {train_time:.2f}s\n")

    # 2. Generate 1000 Held-out calls (unseen wording)
    console.print("Generating 1,000 held-out calls...")
    calls = generate_dataset(1000, seed=999, violation_rate=0.5, split="heldout")
    
    # 3. Audit
    console.print("Auditing...")
    start_audit = time.perf_counter()
    results = [auditor.audit(call) for call in calls]
    audit_time = time.perf_counter() - start_audit
    
    calls_per_sec = len(calls) / audit_time
    ms_per_call = (audit_time / len(calls)) * 1000

    # 4. Calculate Metrics
    tp, fp, fn, tn = 0, 0, 0, 0
    per_rule_stats = {}

    for call, verdict in zip(calls, results):
        true_rules = {r for r, _ in call.labels}
        pred_rules = {v.rule_id for v in verdict.violations}
        
        # S* maps to any S1-S4 in ground truth
        pred_soft = any(p.startswith("S") for p in pred_rules)
        true_soft = any(t.startswith("S") for t in true_rules)

        is_clean_true = len(true_rules) == 0
        is_clean_pred = len(pred_rules) == 0

        if is_clean_true and is_clean_pred:
            tn += 1
        elif not is_clean_true and not is_clean_pred:
            tp += 1
            # Track per-rule match (for hard rules)
            for tr in true_rules:
                if tr in pred_rules:
                    per_rule_stats[tr] = per_rule_stats.get(tr, {"tp": 0, "total": 0})
                    per_rule_stats[tr]["tp"] += 1
        elif is_clean_true and not is_clean_pred:
            fp += 1
        elif not is_clean_true and is_clean_pred:
            fn += 1

    precision = tp / (tp + fp) if (tp + fp) > 0 else 0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0
    f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) > 0 else 0

    # 5. Display Results
    table = Table(title="System Performance")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")
    
    table.add_row("Total Calls", str(len(calls)))
    table.add_row("True Positives", str(tp))
    table.add_row("False Positives", str(fp))
    table.add_row("False Negatives", str(fn))
    table.add_row("True Negatives", str(tn))
    table.add_row("Precision", f"{precision:.2%}")
    table.add_row("Recall", f"{recall:.2%}")
    table.add_row("F1 Score", f"{f1:.2%}")
    console.print(table)

    speed_table = Table(title="Latency & Throughput")
    speed_table.add_column("Metric", style="cyan")
    speed_table.add_column("Value", style="green")
    speed_table.add_row("Total Audit Time", f"{audit_time:.3f}s")
    speed_table.add_row("Throughput", f"{calls_per_sec:.1f} calls/sec")
    speed_table.add_row("Latency", f"{ms_per_call:.2f} ms/call")
    console.print(speed_table)
    
    console.print("[bold green]✅ Benchmark Complete[/bold green]")

if __name__ == "__main__":
    run_benchmark()