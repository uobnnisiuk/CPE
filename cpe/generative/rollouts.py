"""DSPy BestOfN. The host supplies a bounded generation and a public reward."""
from importlib import metadata, util
import os
from pathlib import Path

from ..plant import Halt, digest, read, require

RELEASE = "3.5.1"
SOURCE = "d228b6bd67fb5b1b67869ba39a714cb04362bd117707509d16860bb8ff3694e4"


def load():
    try:
        require(os.getenv("LITELLM_LOCAL_MODEL_COST_MAP") == "True"
                and not os.getenv("LITELLM_MODEL_COST_MAP_URL"), "offline environment required")
        dist = metadata.distribution("dspy")
        spec = util.find_spec("dspy")
        root = Path(dist.locate_file("dspy"))
        require(dist.version == RELEASE and spec and spec.origin == str(root/"__init__.py")
                and digest(read(root/"predict/best_of_n.py")) == SOURCE, "DSPy revision")
        import dspy
        require(dspy.__version__ == RELEASE, "DSPy runtime")
        return dspy
    except (ImportError, ValueError, OSError, RuntimeError) as exc:
        raise Halt("DSPy unavailable") from exc


class Abort(BaseException):
    """Escape BestOfN's internal exception handler without a retry or a log dump."""


def best(prompt, temperatures, generate, inspect):
    """Library controls rollout IDs, evaluation order, ranking and early stopping."""
    dspy = load()
    from dspy.lm15 import Message, Response, Usage

    rows = []
    issued = []
    require(1 <= len(temperatures) <= 3, "rollout bounds")

    class Engine:
        def complete(self, request):
            # DSPy otherwise translates host stops to generic provider errors.
            try:
                return self.once(request)
            except Exception as exc:
                raise Abort from exc

        def once(self, request):
            index = len(issued)
            require(index == len(rows) < len(temperatures) and not request.tools
                    and len(request.messages) == 1 and request.messages[0].text == prompt
                    and request.config.temperature == 1.0, "unexpected rollout")
            actual = temperatures[index] if temperatures[index] is not None else request.config.temperature
            issued.append(actual)
            result = generate(index, actual)
            return Response(None, request.model, Message.assistant(result), "stop", Usage())

    class Program(dspy.Module):
        def get_lm(self):
            return dspy.settings.lm

        def set_lm(self, lm):
            self.local = lm

        def forward(self, question):
            try:
                number = self.local.kwargs["rollout_id"]
                require(number == len(issued), "rollout id")
                output, = self.local(question)
                return dspy.Prediction(index=number, answer=output)
            except Exception as exc:
                raise Abort from exc

    def reward(inputs, prediction):
        try:
            index = prediction.index
            require(index == len(rows) == len(issued)-1 and inputs["question"] == prompt, "reward order")
            value = inspect(index, prediction.answer)
            require(0 <= value <= 1, "reward range")
            rows.append(value)
            return value
        except Exception as exc:
            raise Abort from exc

    lm = dspy.BaseLM("local/production", engine=Engine(), cache=False, num_retries=0, rollout_id=0)
    try:
        with dspy.context(lm=lm, trace=[], disable_history=True, callbacks=[], num_threads=1):
            sampler = dspy.BestOfN(module=Program(), N=len(temperatures), reward_fn=reward, threshold=1.0)
            prediction = sampler(question=prompt)
    except Abort as exc:
        cause = exc.__cause__
        if isinstance(cause, Halt):
            raise cause
        raise Halt("candidate operation failed") from cause
    except Exception as exc:
        raise Halt("DSPy failed") from exc
    require(prediction is not None and len(issued) == len(rows)
            and prediction.index == max(range(len(rows)), key=rows.__getitem__)
            and 1 not in rows[:-1] and (rows[-1] == 1 or len(rows) == len(temperatures)),
            "unverified library result")
    return prediction.index, rows
