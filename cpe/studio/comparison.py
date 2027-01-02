"""Fixed research arms. Orders cannot select a model or change a prompt template."""
from ..generative.llama import Installation, Local, STATIONS

COMPONENTS = ("part","oracle","partprep","oracleprep","leadprep")
PARTIAL = (*COMPONENTS, "allocate")

FACTORIAL = ("tuned","pivotwork","combined")
SELECTED = "both"  # E242 public selection, research comparisons only.
ANALOGY = ("exemplar","selective")
BRIEFING = "front"  # Frozen E248 public selection for the research arm only.
EXAMPLE = "source"  # Candidate for the frozen comparison.
DUTIES = ("unitfirst","retune","ifblocked","viable","anchor","earlyanchor","linkwork","jointduty","wholeduty","viewduty","readduty",
          "editduty","sampleduty","returnwork")
SHARING = ("cohere","concise")
PAIRED = ("pairwork","receiver","adaptwork","relation","locate","observe","remainder",*SHARING)
REGROUP = ("regroup",*PAIRED)
RECOVERY = (*REGROUP,"legacy","reclaim","contextual","composemap","reframe",*FACTORIAL,*ANALOGY,"handoff","briefing",*DUTIES)

DEVICES = {
    "base": STATIONS["q40-8k"],
    "mid": Installation("E176_8", "qwen3-8b-q4_k_m",
                        "d98cdcbd03e17ce47681435b5150e34c1417f50b5c0019dd560e4882c5745785",
                        context=8192),
    "large": Installation("E176_14", "qwen3-14b-q4_k_m",
                          "500a8806e85ee9c83f3ae08420295592451379b4f8cf2d0f41c15dffeb6b81f0",
                          context=8192),
}
ARMS = {size + label: (size, method) for size in DEVICES
        for label, method in (("whole", "retrywhole"), ("unit", "isolateunit"),
                              ("free", "atelier"), ("trans", "translate"))}
OPERATING = {
    size+style+block: (size,style,seed)
    for size,styles in (("base",("free","visible","plain","work","trait","phase","probe","scope","joint","reuse","forward","fresh","compact","clauses","contrast","unit","witness","predict","alone","guide","prep","fit","fold","emit","pool","join","weave","bridge","span","block","adapt","compose","falsify","reapply","modeltest","informedtest","informedunit","redirect","evidence","collect","resume","watch","refocus",*RECOVERY,*PARTIAL)),
                        ("mid",("plain","phase")),("large",("plain","alone","unit","adapt")))
    for style in styles for block,seed in (("a",71),("b",83))
}
PLANS = {"modeltest":"isolateunit","informedtest":"isolateunit","informedunit":"isolateunit","reapply":"isolateunit","falsify":"isolateunit","compose":"isolateunit","adapt":"isolateunit","block":"isolateunit","span":"isolateunit","bridge":"isolateunit","weave":"isolateunit","join":"isolateunit","pool":"isolateunit","emit":"isolateunit","fold":"isolateunit","fit":"isolateunit","alone":"retrywhole","guide":"retrywhole","prep":"isolateunit","unit":"isolateunit","witness":"isolateunit","free":"atelier","visible":"atelier","compact":"compactcase"}
PLANS.update(dict.fromkeys((*PARTIAL,"redirect","evidence","watch","refocus",*RECOVERY),"isolateunit"))
PLANS.update(dict.fromkeys(("collect","resume"),"retrywhole"))
ALL = dict(ARMS, **{key:(size,PLANS.get(style,"translate"))
                    for key,(size,style,_) in OPERATING.items()})


def policy(mode):
    return ALL[mode][1] if mode in ALL else mode


class Comparison(Local):
    def __init__(self, mode):
        self.size, _ = ALL[mode]
        self._installation = DEVICES[self.size]

    @property
    def profile(self):
        return dict(super().profile, threads=8,
                    template="chatml" if self.size == "base" else "qwen3-thinking-disabled")

    def prompt(self, message):
        text = super().prompt(message)
        if self.size == "base":
            return text
        # Qwen3 enable_thinking=False, before the existing completion prefix.
        marker = "<|im_start|>assistant\n"
        return text.replace(marker, marker + "<think>\n\n</think>\n\n", 1)
