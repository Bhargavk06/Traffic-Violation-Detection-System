from PyQt5.QtWidgets import QFileDialog, QMessageBox

from Database import Database
from add_windows.AddMainWindow import AddMainWindow


class AddCamera(AddMainWindow):
    def __init__(self, parent=None):
        super().__init__(parent, "UI/AddCamera.ui")
        self.file_browse.clicked.connect(lambda: self.getFile(self.file))
        self.parent_window = parent  # Store reference to parent

    def addToDatabase(self):
        try:
            # Get values from UI
            camera_id = str(self.id.text()).strip()
            group = str(self.group.text()).strip()
            location = str(self.location.text()).strip()
            x_coord = str(self.x_coord.text()).strip()
            y_coord = str(self.y_coord.text()).strip()
            file_path = str(self.file.text()).strip()
            
            # Validate required fields
            if not camera_id:
                QMessageBox.warning(self, "Error", "Camera ID is required!")
                return
            if not location:
                QMessageBox.warning(self, "Error", "Location is required!")
                return
            if not file_path:
                QMessageBox.warning(self, "Error", "Feed file is required!")
                return
                
            # Convert coordinates to float
            try:
                x = float(x_coord) if x_coord else 0.0
                y = float(y_coord) if y_coord else 0.0
            except ValueError:
                QMessageBox.warning(self, "Error", "Invalid coordinates! Use numbers only.")
                return
            
            # Add camera group if it doesn't exist
            try:
                db = Database.get_instance()
                db.insert_into_camera_group(group)
                print(f"Added camera group: {group}")
            except Exception as e:
                print(f"Camera group {group} might already exist: {e}")
            
            print(f"Adding camera: ID={camera_id}, Location={location}, Group={group}, File={file_path}")
            Database.get_instance().insert_into_camera(camera_id, location, x, y, group, file_path)
            print("Camera added successfully!")
            
            QMessageBox.information(self, "Success", "Camera added successfully!")
            
            # Refresh the parent window's camera lists
            if self.parent_window:
                self.parent_window.refreshCameraLists()
            
            self.destroy()
            
        except Exception as e:
            print(f"Error adding camera: {e}")
            import traceback
            traceback.print_exc()
            QMessageBox.critical(self, "Error", f"Failed to add camera: {str(e)}")


    def getFile(self, lineEdit):
        file_path, _ = QFileDialog.getOpenFileName(
            self, 
            "Select Video File", 
            "", 
            "Video Files (*.mp4 *.avi *.mov);;All Files (*)"
        )
        if file_path:
            lineEdit.setText(file_path)