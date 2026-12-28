"""Optional higher-flow native balanced feeder, no geometry rotation.
Requires verified balanced_feeder.py adjacent/importable. The baseline plate
and ring must be kept at their authored spatial orientation, with existing
two-color optics. This changes cadence only, not optics or amplitudes.
"""
from balanced_feeder import Cadence,BalancedExchange
from dataclasses import dataclass
from fractions import Fraction

@dataclass(frozen=True)
class StationaryFlowCadence(Cadence):
    @property
    def event_rate(self):
        # 3x long / 2x short, grain kernel unchanged; actual rate capped by
        # available distinct integer carrier cycles and unique resident slots.
        return 36 if self.style=='long' else 48

    @property
    def travel_samples(self):
        # Native calm/short transfer time stays unchanged.
        return super().travel_samples

def stationary_flow(base_x,base_y,source_hz,style,seed,angle_fn,diameter_px=960,**kwargs):
    c=StationaryFlowCadence.create(source_hz,style,**kwargs)
    return BalancedExchange(base_x,base_y,c,seed,angle_fn,diameter_px)
