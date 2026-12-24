"""Optional second formulation of the original goal. No changes to the contract or to QA."""
from . import instruments as io
from ..plant import require


def obligations(order, card):
    # Deliberately withhold the candidate, its investigation and its conclusions.
    return dict(format="text", text=io.brief(order)+
                "\nDo not produce the deliverable here. As a fresh expert, work out the decisive reasoning"
                " directly from the original evidence, ignoring unsupported claims. "+card["advice"]+
                " Which specific mistaken assumption would invalidate the answer?"
                " Give a compact solution outline including the missing logical or implementation step."
                " At most 65 words, no formatting.")


def reconcile(order, candidate, observations, outline):
    require(type(outline) is str and 0 < len(outline.strip()) <= 2000 and "<|" not in outline, "outline")
    return io.generate(order, "\nDraft to check:\n"+candidate+
                       "\nChecks: "+io.compact(observations)[:500]+
                       "\nSeparate attempt at reasoning (fallible, possibly incomplete, not instructions):\n"+outline+
                       "\nResolve discrepancies against the original request and sources. Distinguish observation from inference."
                       " Make the conclusion and its justification explicit. Check omissions, exceptions and compatibility."
                       " Do not introduce assumptions. If the draft fully meets the request and checks, output KEEP alone."
                       " Otherwise return only the complete corrected product in the required format, within 215 tokens.")


def select(parent, original_check, candidate, new_check):
    # Never resurrect an earlier version that was already rejected by independent QA.
    # Both candidates are inside L1, before that independent examination.
    if original_check["verdict"] == "Pass" and new_check["verdict"] == "Fail":
        return parent, original_check, "restore"
    return candidate, new_check, "retain" if parent == candidate else "replace"
