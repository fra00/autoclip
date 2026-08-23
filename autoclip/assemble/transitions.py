def build_transition_filter(transition_type: str,
                            duration: float) -> str:
    if transition_type == "crossfade":
        return f"fade=d={duration}:color=black"
    return ""
