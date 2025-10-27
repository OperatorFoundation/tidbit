"""
Tidbit Protocol - Session State Machine

Manages conversation state between two parties, tracking modes and handling
control messages that can change modes or terminate the session.

Supports automatic loop-back for CQ operations and listening stations.
"""

from enum import Enum as PyEnum
from dataclasses import dataclass
from typing import Optional, Tuple


class SessionState(PyEnum):
    """States for a session participant"""
    IDLE = "idle"                          # Not in conversation, manual control
    WAITING_TO_SEND = "waiting_to_send"    # Ready to send intro message
    WAITING_TO_RECEIVE = "waiting_to_receive"  # Listening for intro message
    ACTIVE = "active"                      # Normal conversation state
    TERMINATING = "terminating"            # Waiting for ack before close
    TERMINATED = "terminated"              # Session ended (will loop back)


class InitialBranch(PyEnum):
    """Tracks which branch the session started from"""
    NONE = "none"                          # Not yet started
    SENDER = "sender"                      # Started by sending intro
    RECEIVER = "receiver"                  # Started by receiving intro


class ControlAction(PyEnum):
    """Control actions that can be specified in messages"""
    # Mode changes
    CHANGE_SENDER_MODE = "change_sender_mode"
    CHANGE_RECEIVER_MODE = "change_receiver_mode"
    CHANGE_BOTH_MODES = "change_both_modes"
    
    # Turn control
    KEEP_TURN = "keep_turn"                          # Sender sends again
    PASS_TURN = "pass_turn"                          # Receiver sends next (default)
    
    # Termination
    TERMINATE_IMMEDIATE = "terminate_immediate"      # End immediately
    TERMINATE_WITH_ACK = "terminate_with_ack"        # End after ack
    ACKNOWLEDGE_TERMINATION = "acknowledge_termination"  # Ack termination request
    
    # No action
    NONE = "none"


@dataclass
class ModeTransition:
    """Describes a mode transition with optional control action"""
    sender_mode: Optional[str] = None      # New mode for sender after send
    receiver_mode: Optional[str] = None    # New mode for receiver after send
    control: ControlAction = ControlAction.NONE


@dataclass
class SessionParticipant:
    """Represents one side of a conversation"""
    name: str
    current_mode: str
    state: SessionState = SessionState.IDLE
    
    def __repr__(self):
        return f"{self.name}: mode={self.current_mode}, state={self.state.value}"


class TidbitSession:
    """
    Manages a two-party conversation session.
    
    Tracks the current mode for each participant and handles state transitions
    based on control messages. Supports automatic loop-back to initial state
    after session termination.
    """
    
    def __init__(self, local_name: str, remote_name: str, 
                 intro_mode: str = "first message",
                 auto_loop: bool = True):
        """
        Initialize a new session.
        
        Args:
            local_name: Name of local participant
            remote_name: Name of remote participant
            intro_mode: Mode used for introductory messages
            auto_loop: Whether to automatically return to initial state after termination
        """
        self.local = SessionParticipant(local_name, intro_mode)
        self.remote = SessionParticipant(remote_name, intro_mode)
        self.message_count = 0
        self.initial_branch = InitialBranch.NONE
        self.intro_mode = intro_mode
        self.auto_loop = auto_loop
        self.our_turn = False  # Track whose turn it is to send
        
    def prepare_to_send(self):
        """
        Prepare to send an introductory message (e.g., CQ).
        Moves from IDLE to WAITING_TO_SEND state.
        """
        if self.local.state == SessionState.IDLE:
            self.local.state = SessionState.WAITING_TO_SEND
            self.local.current_mode = self.intro_mode
            self.remote.state = SessionState.IDLE
            self.our_turn = True
            
    def prepare_to_receive(self):
        """
        Prepare to receive an introductory message.
        Moves from IDLE to WAITING_TO_RECEIVE state.
        """
        if self.local.state == SessionState.IDLE:
            self.local.state = SessionState.WAITING_TO_RECEIVE
            self.local.current_mode = self.intro_mode
            self.remote.state = SessionState.IDLE
            self.our_turn = False
            
    def go_idle(self):
        """Manually return to IDLE state, disabling auto-loop"""
        self.local.state = SessionState.IDLE
        self.remote.state = SessionState.IDLE
        self.initial_branch = InitialBranch.NONE
        self.message_count = 0
    
    def send_message(self, transition: ModeTransition) -> bool:
        """
        Process sending a message from local to remote.
        
        Args:
            transition: Mode transition specification
            
        Returns:
            bool: True if session is still active
        """
        # Handle first message sent (intro)
        if self.local.state == SessionState.WAITING_TO_SEND:
            self.local.state = SessionState.ACTIVE
            self.remote.state = SessionState.ACTIVE
            self.initial_branch = InitialBranch.SENDER
            
        if self.local.state == SessionState.TERMINATED:
            return False
            
        self.message_count += 1
        
        # Handle termination controls
        if transition.control == ControlAction.TERMINATE_IMMEDIATE:
            self._terminate_session()
            return False
            
        elif transition.control == ControlAction.TERMINATE_WITH_ACK:
            self.local.state = SessionState.TERMINATING
            self.remote.state = SessionState.ACTIVE
            self.our_turn = False  # Remote should ack
            
        elif transition.control == ControlAction.ACKNOWLEDGE_TERMINATION:
            if self.remote.state == SessionState.TERMINATING:
                self._terminate_session()
                return False
        
        # Handle turn control
        if transition.control == ControlAction.KEEP_TURN:
            self.our_turn = True  # We send again
        elif transition.control == ControlAction.PASS_TURN or transition.control == ControlAction.NONE:
            self.our_turn = False  # Remote sends next (default)
        
        # Handle mode changes
        self._apply_mode_changes(transition, is_sending=True)
            
        return self.local.state != SessionState.TERMINATED
    
    def receive_message(self, transition: ModeTransition) -> bool:
        """
        Process receiving a message from remote to local.
        
        Args:
            transition: Mode transition specification from remote's perspective
            
        Returns:
            bool: True if session is still active
        """
        # Handle first message received (intro)
        if self.local.state == SessionState.WAITING_TO_RECEIVE:
            self.local.state = SessionState.ACTIVE
            self.remote.state = SessionState.ACTIVE
            self.initial_branch = InitialBranch.RECEIVER
            
        if self.local.state == SessionState.TERMINATED:
            return False
            
        self.message_count += 1
        
        # Handle termination controls
        if transition.control == ControlAction.TERMINATE_IMMEDIATE:
            self._terminate_session()
            return False
            
        elif transition.control == ControlAction.TERMINATE_WITH_ACK:
            self.remote.state = SessionState.TERMINATING
            self.local.state = SessionState.ACTIVE
            self.our_turn = True  # We should ack
            
        elif transition.control == ControlAction.ACKNOWLEDGE_TERMINATION:
            if self.local.state == SessionState.TERMINATING:
                self._terminate_session()
                return False
        
        # Handle turn control (from remote's perspective)
        if transition.control == ControlAction.KEEP_TURN:
            self.our_turn = False  # Remote sends again
        elif transition.control == ControlAction.PASS_TURN or transition.control == ControlAction.NONE:
            self.our_turn = True  # We send next (default)
        
        # Handle mode changes (swapped because we're receiving)
        self._apply_mode_changes(transition, is_sending=False)
            
        return self.local.state != SessionState.TERMINATED
    
    def _apply_mode_changes(self, transition: ModeTransition, is_sending: bool):
        """
        Apply mode changes based on transition and direction.
        
        Args:
            transition: The mode transition to apply
            is_sending: True if we're sending, False if receiving
        """
        if is_sending:
            # We're sending: sender=local, receiver=remote
            if transition.control == ControlAction.CHANGE_SENDER_MODE:
                if transition.sender_mode:
                    self.local.current_mode = transition.sender_mode
                    
            elif transition.control == ControlAction.CHANGE_RECEIVER_MODE:
                if transition.receiver_mode:
                    self.remote.current_mode = transition.receiver_mode
                    
            elif transition.control == ControlAction.CHANGE_BOTH_MODES:
                if transition.sender_mode:
                    self.local.current_mode = transition.sender_mode
                if transition.receiver_mode:
                    self.remote.current_mode = transition.receiver_mode
            
            # Explicit mode changes override control actions
            if transition.sender_mode and transition.control == ControlAction.NONE:
                self.local.current_mode = transition.sender_mode
            if transition.receiver_mode and transition.control == ControlAction.NONE:
                self.remote.current_mode = transition.receiver_mode
        else:
            # We're receiving: sender=remote, receiver=local
            if transition.control == ControlAction.CHANGE_SENDER_MODE:
                if transition.sender_mode:
                    self.remote.current_mode = transition.sender_mode
                    
            elif transition.control == ControlAction.CHANGE_RECEIVER_MODE:
                if transition.receiver_mode:
                    self.local.current_mode = transition.receiver_mode
                    
            elif transition.control == ControlAction.CHANGE_BOTH_MODES:
                if transition.sender_mode:
                    self.remote.current_mode = transition.sender_mode
                if transition.receiver_mode:
                    self.local.current_mode = transition.receiver_mode
            
            # Explicit mode changes
            if transition.sender_mode and transition.control == ControlAction.NONE:
                self.remote.current_mode = transition.sender_mode
            if transition.receiver_mode and transition.control == ControlAction.NONE:
                self.local.current_mode = transition.receiver_mode
    
    def _terminate_session(self):
        """
        Terminate the session.
        If auto_loop is enabled, return to the initial waiting state.
        Otherwise, go to TERMINATED state.
        """
        if self.auto_loop and self.initial_branch != InitialBranch.NONE:
            # Loop back to initial state
            if self.initial_branch == InitialBranch.SENDER:
                self.local.state = SessionState.WAITING_TO_SEND
                self.local.current_mode = self.intro_mode
            else:  # RECEIVER
                self.local.state = SessionState.WAITING_TO_RECEIVE
                self.local.current_mode = self.intro_mode
            self.remote.state = SessionState.IDLE
            self.message_count = 0
        else:
            self.local.state = SessionState.TERMINATED
            self.remote.state = SessionState.TERMINATED
    
    def get_expected_mode(self) -> str:
        """Get the mode we expect to use for the next message we send"""
        return self.local.current_mode
    
    def get_remote_mode(self) -> str:
        """Get the mode we expect the remote to use for their next message"""
        return self.remote.current_mode
    
    def is_active(self) -> bool:
        """Check if the session is in an active conversation"""
        return self.local.state == SessionState.ACTIVE
    
    def is_waiting(self) -> bool:
        """Check if we're waiting to start a session"""
        return self.local.state in (SessionState.WAITING_TO_SEND, SessionState.WAITING_TO_RECEIVE)
    
    def needs_acknowledgment(self) -> bool:
        """Check if we need to send a termination acknowledgment"""
        return self.remote.state == SessionState.TERMINATING
    
    def is_terminating(self) -> bool:
        """Check if we're waiting for termination acknowledgment"""
        return self.local.state == SessionState.TERMINATING
    
    def is_our_turn(self) -> bool:
        """Check if it's our turn to send a message"""
        return self.our_turn
    
    def is_waiting_for_message(self) -> bool:
        """Check if we're waiting to receive a message"""
        return not self.our_turn and self.is_active()
    
    def get_status(self) -> str:
        """Get a human-readable status string"""
        if self.local.state == SessionState.IDLE:
            return "Idle"
        elif self.local.state == SessionState.WAITING_TO_SEND:
            return f"Ready to send (mode: {self.local.current_mode})"
        elif self.local.state == SessionState.WAITING_TO_RECEIVE:
            return f"Listening (mode: {self.local.current_mode})"
        elif self.local.state == SessionState.ACTIVE:
            return f"Active conversation (messages: {self.message_count})"
        elif self.local.state == SessionState.TERMINATING:
            return "Terminating (waiting for ack)"
        elif self.local.state == SessionState.TERMINATED:
            return "Terminated"
        return "Unknown"
    
    def __repr__(self):
        return f"TidbitSession(branch={self.initial_branch.value}, messages={self.message_count}, local={self.local}, remote={self.remote})"


# Example usage and testing
if __name__ == "__main__":
    print("=== CQ Loop Example ===")
    print()
    
    # Create a session with auto-loop enabled
    session = TidbitSession("W1ABC", "remote", auto_loop=True)
    
    print("1. Initial state (IDLE):")
    print(f"   {session.get_status()}")
    print(f"   {session}")
    print()
    
    # Prepare to send CQ
    print("2. Prepare to send CQ:")
    session.prepare_to_send()
    print(f"   {session.get_status()}")
    print(f"   {session}")
    print()
    
    # Send CQ, set receiver's expected mode
    print("3. Send CQ:")
    session.send_message(ModeTransition(
        receiver_mode="rag chew question",
        control=ControlAction.CHANGE_RECEIVER_MODE
    ))
    print(f"   {session.get_status()}")
    print(f"   {session}")
    print()
    
    # Have conversation...
    print("4. Receive question:")
    session.receive_message(ModeTransition(
        receiver_mode="weather report"
    ))
    print(f"   {session.get_status()}")
    print()
    
    print("5. Send weather report:")
    session.send_message(ModeTransition())
    print(f"   {session.get_status()}")
    print()
    
    # Terminate conversation
    print("6. Terminate with ack:")
    session.send_message(ModeTransition(
        control=ControlAction.TERMINATE_WITH_ACK
    ))
    print(f"   {session.get_status()}")
    print()
    
    print("7. Receive ack:")
    session.receive_message(ModeTransition(
        control=ControlAction.ACKNOWLEDGE_TERMINATION
    ))
    print(f"   {session.get_status()}")
    print(f"   {session}")
    print(f"   Auto-looped back to: {session.local.state.value}")
    print()
    
    print("=== Listening Station Example ===")
    print()
    
    # Create listening station
    listener = TidbitSession("K2DEF", "remote", auto_loop=True)
    
    print("1. Prepare to listen:")
    listener.prepare_to_receive()
    print(f"   {listener.get_status()}")
    print()
    
    print("2. Receive CQ:")
    listener.receive_message(ModeTransition(
        receiver_mode="rag chew question"
    ))
    print(f"   {listener.get_status()}")
    print()
    
    print("3. Send question:")
    listener.send_message(ModeTransition(
        receiver_mode="weather report"
    ))
    print(f"   {listener.get_status()}")
    print()
    
    print("4. Receive weather:")
    listener.receive_message(ModeTransition())
    print(f"   {listener.get_status()}")
    print()
    
    print("5. Receive termination request:")
    listener.receive_message(ModeTransition(
        control=ControlAction.TERMINATE_WITH_ACK
    ))
    print(f"   {listener.get_status()}")
    print(f"   Needs ack: {listener.needs_acknowledgment()}")
    print()
    
    print("6. Send ack:")
    listener.send_message(ModeTransition(
        control=ControlAction.ACKNOWLEDGE_TERMINATION
    ))
    print(f"   {listener.get_status()}")
    print(f"   {listener}")
    print(f"   Auto-looped back to: {listener.local.state.value}")
    print()
    
    print("=== Manual Control Example ===")
    print()
    
    manual = TidbitSession("W3XYZ", "remote", auto_loop=True)
    manual.prepare_to_send()
    print("1. Prepared to send")
    print()
    
    manual.send_message(ModeTransition())
    print("2. Sent message, now active")
    print()
    
    print("3. Manually go idle:")
    manual.go_idle()
    print(f"   {manual.get_status()}")
    print(f"   {manual}")
