# WARP3/projects/skills/code/observer_pattern.py
#
# ============================================================================
#  Pathway   : WARP3/projects/skills/code/observer_pattern.py
#  Used by   : nothing yet — it is new.
#  Uses      : typing.
#  Description:
#    Implement the algorithm or pattern 'Observer pattern' as a small Python
#    module. What it is: In software design and software engineering, the
#    observer pattern is a software design pattern in which an object, called
#    the subject, maintains a list of its dependents, called observers, and
#    automatically notifies them of any state changes, typical... Use the
#    standard library only; no input, files or network. Name the main
#    function or class after the topic, so a test can call it on its own
#    cases.
#  User intention:
#    Implement the algorithm or pattern 'Observer pattern' as a small Python
#    module. What it is: In software design and software engineering, the
#    observer pattern is a software design pattern in which an object, called
#    the subject, maintains a list of its dependents, called observers, and
#    automatically notifies them of any state changes, typical... Use the
#    standard library only; no input, files or network. Name the main
#    function or class after the topic, so a test can call it on its own
#    cases. (from stated)
# ============================================================================
"""
The pathway: projects/skills/code/observer_pattern.py
Used by: software engineers, designers, and pattern testers
Uses: the standard library to maintain a list of dependents and notify them
User intention notes: Implement the algorithm or pattern 'Observer pattern' as a small Python module.
"""

from typing import Callable, List, Optional, Protocol, runtime_checkable


@runtime_checkable
class Observer(Protocol):
    """
    Intention: Define the contract for any object that can be notified of state changes.
    """
    def update(self, subject: 'Subject', value: Optional[str] = None) -> None:
            """
            Intention: Execute the logic when the subject notifies this observer.
            """
            print(f"Observer {self} received update from {subject}: {value}")


class Subject:
    """
    Intention: The core object that maintains a list of observers and triggers updates.
    """

    def __init__(self, name: str = "Subject") -> None:
        self._name: str = name
        self._observers: List[Observer] = []
        self._state: Optional[str] = None

    def attach(self, observer: Observer) -> None:
        """
        Intention: Add a new observer to the internal list if not already attached.
        """
        if observer not in self._observers:
            self._observers.append(observer)

    def detach(self, observer: Observer) -> None:
        """
        Intention: Remove a specific observer from the internal list.
        """
        if observer in self._observers:
            self._observers.remove(observer)

    def notify(self, value: Optional[str] = None) -> None:
        """
        Intention: Iterate through the observer list and call update on each.
        """
        for observer in self._observers:
            observer.update(self, value)

    def set_state(self, value: str) -> None:
        """
        Intention: Update the internal state and trigger a notification to observers.
        """
        self._state = value
        self.notify(value)

    def get_state(self) -> Optional[str]:
        """
        Intention: Retrieve the current state of the subject without side effects.
        """
        return self._state

    def __repr__(self) -> str:
        """
        Intention: Provide a string representation showing the name and current state.
        """
        return f"<Subject(name={self._name!r}, state={self._state!r})>"


def create_observer_pattern(name: str = "Subject") -> Subject:
    """
    Intention: Factory function to instantiate a new Subject ready for observers.
    """
    return Subject(name=name)


def run_observer_demo() -> None:
    """
    Intention: A self-contained entry point to demonstrate the pattern in action.
    """
    subject = create_observer_pattern("Temperature")

    def on_change(temp: str) -> None:
        print(f"  -> Temperature is now {temp}")

    def on_change_with_context(temp: str) -> None:
        print(f"  -> Contextual update: {temp}")

    subject.attach(on_change)
    subject.attach(on_change_with_context)

    subject.set_state("25.0")
    subject.set_state("26.5")

    subject.detach(on_change)
    subject.set_state("27.0")


if __name__ == "__main__":
    run_observer_demo()