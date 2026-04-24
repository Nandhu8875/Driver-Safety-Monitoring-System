"""modules package — integrated safety system exports."""
from .camera          import Camera
from .behaviour       import BehaviourDetector, BehaviourResult
from .bac_simulator   import BACSimulator
from .alcohol_scorer  import AlcoholScorer, AlcoholBreakdown
from .vehicle_monitor import VehicleMonitor, VehicleState
from .password_test   import PasswordTest
from .risk_engine     import RiskEngine, RiskResult
from .session_manager import SessionManager
from .hardware_sim    import HardwareSimulator
from .logger          import SessionLogger
from .serial_bridge   import SerialBridge

__all__ = [
    "Camera", "BehaviourDetector", "BehaviourResult",
    "BACSimulator", "AlcoholScorer", "AlcoholBreakdown",
    "VehicleMonitor", "VehicleState",
    "PasswordTest", "RiskEngine", "RiskResult",
    "SessionManager", "HardwareSimulator", "SessionLogger",
    "SerialBridge",
]
