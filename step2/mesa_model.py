from mesa import Model


class TransportModel(Model):
    def step(self) -> None:
        # 复用现有业务仿真，统一从这里驱动一次时间推进
        from .model import tick
        tick()


transport_model = TransportModel()


