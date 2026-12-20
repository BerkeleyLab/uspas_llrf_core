from .cavity import Cavity
from .llrf_dsp import LLRFLoop
import cocotb
from cocotb.queue import Queue
from cocotb.triggers import Timer
from typing import Optional
from abc import ABC, abstractmethod


class Element(ABC):
    """General RF element
    """
    def __init__(
        self,
        delay_ns: float = 0.1,
        i_queue: Optional[Queue] = None,
        o_queue: Optional[Queue] = None,
    ) -> None:
        self._delay = delay_ns
        self.i_queue = i_queue
        self.o_queue = o_queue
        cocotb.start_soon(self.run())

    @property
    def delay(self) -> float:
        return self._delay

    @delay.setter
    def delay(self, val: float) -> None:
        self._delay = val

    @abstractmethod
    def step(self, in_val):
        return

    async def run(self) -> None:
        while True:
            in_val = await self.i_queue.get()
            await Timer(self.delay, 'ns')
            out_val = self.step(in_val)
            await self.o_queue.put(out_val)


class HPA(Element):
    """
    Model of a High power Amplifier.
    """

    def __init__(self, gain: float = 1.0,
                 delay_ns: float = 0.1,
                 i_queue: Optional[Queue] = None,
                 o_queue: Optional[Queue] = None) -> None:
        self._gain = gain
        super().__init__(delay_ns, i_queue, o_queue)

    @property
    def gain(self) -> float:
        return self._gain

    @gain.setter
    def gain(self, val: float) -> None:
        self._gain = val

    def step(self, in_val):
        return in_val * self.gain


class CAV(Cavity, Element):
    """
    Model of a RF cavity as a cocotb element: the discrete LTI model of
    Cavity (doc/lti.ipynb), with a delay.
    """

    def __init__(self,
                 delay_ns: float = 0.1,
                 conf='LEMP',
                 llrf: LLRFLoop = LLRFLoop(),
                 i_queue: Optional[Queue] = None,
                 o_queue: Optional[Queue] = None, ) -> None:
        Cavity.__init__(self, conf, llrf.config)
        Element.__init__(self, delay_ns, i_queue, o_queue)


class Plant:
    """Model of an RF plant including HPA, cavity
    """
    def __init__(self, conf='LEMP', llrf: LLRFLoop = LLRFLoop()):
        self.i_queue = Queue()
        self.o_queue = Queue()
        self.q = Queue()
        self.hpa = HPA(
            i_queue=self.i_queue, o_queue=self.q,
            gain=10, delay_ns=3)
        self.cav = CAV(
            conf=conf, llrf=llrf, delay_ns=2,
            i_queue=self.q, o_queue=self.o_queue)
