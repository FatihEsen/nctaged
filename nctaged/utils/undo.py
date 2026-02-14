from typing import List, Dict, Any, Tuple
from pathlib import Path

class UndoAction:
    """Base class for undoable actions."""
    def undo(self) -> Tuple[str, bool]:
        """Reverts the action. Returns (message, is_error)."""
        raise NotImplementedError

class MetadataAction(UndoAction):
    """Reverts metadata changes for multiple files."""
    def __init__(self, description: str, changes: List[Tuple[Any, Dict[str, str]]]):
        self.description = description
        self.changes = changes # List of (MusicFile, {field: old_value})

    def undo(self) -> Tuple[str, bool]:
        count = 0
        for music_file, old_values in self.changes:
            for field, value in old_values.items():
                music_file.set_field(field, value)
            count += 1
        return f"Geri alındı: {self.description} ({count} dosya)", False

class RenameAction(UndoAction):
    """Reverts renaming operations."""
    def __init__(self, description: str, changes: List[Tuple[Any, Path, Path]]):
        self.description = description
        self.changes = changes # List of (MusicFile, old_path, current_path)

    def undo(self) -> Tuple[str, bool]:
        undone = 0
        errors = 0
        for music_file, old_path, current_path in self.changes:
            try:
                if not current_path.exists():
                    errors += 1
                    continue
                if old_path.exists():
                    errors += 1
                    continue
                
                current_path.rename(old_path)
                music_file.update_path(old_path)
                undone += 1
            except Exception:
                errors += 1
        
        msg = f"Adlandırma geri alındı: {undone} dosya"
        if errors:
            msg += f" ({errors} hata)"
        return msg, errors > 0

class CoverAction(UndoAction):
    """Reverts cover art changes."""
    def __init__(self, description: str, changes: List[Tuple[Any, Optional[bytes], Optional[str]]]):
        self.description = description
        self.changes = changes # List of (MusicFile, old_image_data, old_mime_type)

    def undo(self) -> Tuple[str, bool]:
        count = 0
        for music_file, old_data, old_mime in self.changes:
            if old_data and old_mime:
                music_file.set_cover_from_data(old_data, old_mime)
            else:
                # Eskiden kapak yoksa temizle
                music_file.remove_cover()
            count += 1
        return f"Kapak geri alındı: {self.description} ({count} dosya)", False

class UndoManager:
    """Manages the undo stack."""
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(UndoManager, cls).__new__(cls)
            cls._instance.stack = []
        return cls._instance

    def push(self, action: UndoAction):
        self.stack.append(action)
        # Sınırla (örn. son 20 işlem)
        if len(self.stack) > 20:
            self.stack.pop(0)

    def undo(self) -> Tuple[str, bool]:
        if not self.stack:
            return "Geri alınacak işlem yok", True
        
        action = self.stack.pop()
        return action.undo()

    def clear(self):
        self.stack = []

# Global instance
undo_manager = UndoManager()
