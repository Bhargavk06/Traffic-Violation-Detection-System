import time
import cv2
import qdarkstyle
import os
from PyQt5 import QtCore, QtWidgets
from PyQt5.QtCore import QTimer
from PyQt5.QtGui import QImage, QPixmap
from PyQt5.QtWidgets import (
    QMainWindow, QStatusBar, QListWidget, QAction, qApp, QMenu, QSizePolicy, QMessageBox, QListWidgetItem
)
from PyQt5.uic import loadUi

from Archive import ArchiveWindow
from Database import Database
from ViolationItem import ViolationItem
from add_windows.AddCamera import AddCamera
from add_windows.AddCar import AddCar
from add_windows.AddRule import AddRule
from add_windows.AddViolation import AddViolation
from processor.MainProcessor import MainProcessor


class MainWindow(QMainWindow):
    def __init__(self):
        super(MainWindow, self).__init__()

        # Ensure correct relative path
        ui_path = os.path.join(os.path.dirname(__file__), 'UI', 'MainWindow.ui')
        loadUi(ui_path, self)

        self.live_preview.setScaledContents(True)
        self.live_preview.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Ignored)

        self.cam_clear_gaurd = False
        self.statusBar = QStatusBar()
        self.setStatusBar(self.statusBar)
        self.statusBar.showMessage("Welcome")

        self.search_button.clicked.connect(self.search)
        self.clear_button.clicked.connect(self.clear)
        self.refresh_button.clicked.connect(self.refresh)

        self.database = Database.get_instance()
        self.database.delete_all_cars()
        self.database.delete_all_violations()

        cam_groups = self.database.get_cam_group_list()
        self.camera_group.clear()
        self.camera_group.addItems(name for name in cam_groups)
        self.camera_group.setCurrentIndex(0)
        self.camera_group.currentIndexChanged.connect(self.camGroupChanged)

        cams = self.database.get_cam_list(self.camera_group.currentText())
        self.cam_selector.clear()
        self.cam_selector.addItems(name for name, location, feed in cams)
        self.cam_selector.setCurrentIndex(0)
        self.cam_selector.currentIndexChanged.connect(self.camChanged)

        self.processor = MainProcessor(self.cam_selector.currentText())

        self.log_tabwidget.clear()
        self.violation_list = QListWidget(self)
        self.search_result = QListWidget(self)
        self.log_tabwidget.addTab(self.violation_list, "Violations")
        self.log_tabwidget.addTab(self.search_result, "Search Result")

        self.feed = None
        self.vs = None
        self.updateCamInfo()
        self.updateLog()
        self.initMenu()

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update_image)
        self.timer.start(50)

    def toggleLight(self):
        self.processor.setLight('Green' if self.processor.getLight() == 'Red' else 'Red')

    def initMenu(self):
        menubar = self.menuBar()
        fileMenu = menubar.addMenu('&File')

        addRec = QMenu("Add Record", self)

        addRec.addAction(self.createAction('Add Car', self.addCar, 'Add Car Manually'))
        addRec.addAction(self.createAction('Add Rule', self.addRule, 'Add Rule Manually'))
        addRec.addAction(self.createAction('Add Violation', self.addViolation, 'Add Violation Manually'))
        addRec.addAction(self.createAction('Add Camera', self.addCamera, 'Add Camera Manually'))

        fileMenu.addMenu(addRec)

        fileMenu.addAction(self.createAction('&Archives', self.showArch, 'Show Archived Records'))

        settingsMenu = menubar.addMenu('&Settings')
        themeMenu = QMenu("Themes", self)
        settingsMenu.addMenu(themeMenu)

        themeMenu.addAction(self.createAction('Dark', lambda: qApp.setStyleSheet(qdarkstyle.load_stylesheet_pyqt5()), 'Apply dark theme'))
        themeMenu.addAction(self.createAction('White', lambda: qApp.setStyleSheet(""), 'Apply light theme'))


        fileMenu.addSeparator()
        fileMenu.addAction(self.createAction('&Exit', qApp.quit, 'Exit application', 'Ctrl+Q'))

    def createAction(self, text, handler, tip, shortcut=None):
        act = QAction(text, self)
        act.setStatusTip(tip)
        if shortcut:
            act.setShortcut(shortcut)
        act.triggered.connect(handler)
        return act

    def keyReleaseEvent(self, event):
        if event.key() == QtCore.Qt.Key_G:
            self.processor.setLight("Green")
        elif event.key() == QtCore.Qt.Key_R:
            self.processor.setLight("Red")
        elif event.key() == QtCore.Qt.Key_S:
            self.toggleLight()

    def addCamera(self):
        AddCamera(parent=self).show()

    def addCar(self):
        AddCar(parent=self).show()

    def addViolation(self):
        AddViolation(parent=self).show()

    def addRule(self):
        AddRule(parent=self).show()

    def showArch(self):
        ArchiveWindow(parent=self).show()

    def update_image(self):
        if self.vs is None:
            return
        ret, frame = self.vs.read()
        if not ret:
            return

        packet = self.processor.getProcessedImage(frame)
        cars_violated = packet['list_of_cars']
        if len(cars_violated)>0:
            for c in cars_violated:
                carId = self.database.get_max_car_id() + 1
                car_img = f'car_{carId}.png'
                cv2.imwrite(f'car_images/{car_img}', c)
                self.database.insert_into_cars(car_id=carId, car_img=car_img)
                self.database.insert_into_violations(
                    camera=self.cam_selector.currentText(),
                    car=carId,
                    rule='1',
                    time=time.time()
                )
            self.updateLog()

        qimg = self.toQImage(packet['frame'])
        self.live_preview.setPixmap(QPixmap.fromImage(qimg))

    def updateCamInfo(self):
        try:
            count, location, self.feed = self.database.get_cam_details(self.cam_selector.currentText())
            
            print(f"Camera details - Count: {count}, Location: {location}, Feed: {self.feed}")
            
            # Check if feed path is already a full path or just filename
            if self.feed and not os.path.isabs(self.feed):
                # If it's just a filename, prepend videos/
                self.feed = 'videos/' + self.feed
            
            # Check if feed exists and is valid
            if not self.feed:
                print("Warning: No feed file specified for camera")
                self.feed = None
                self.vs = None
            else:
                print(f"Attempting to open video file: {self.feed}")
                self.processor = MainProcessor(self.cam_selector.currentText())
                self.vs = cv2.VideoCapture(self.feed)
                
                if not self.vs.isOpened():
                    print(f"Error: Could not open video file: {self.feed}")
                    self.vs = None
            
            self.cam_id.setText(self.cam_selector.currentText())
            self.address.setText(location if location else "Unknown")
            self.total_records.setText(str(count))
            
        except Exception as e:
            print(f"Error in updateCamInfo: {e}")
            import traceback
            traceback.print_exc()
            # Set default values on error
            self.feed = None
            self.vs = None
            self.cam_id.setText(self.cam_selector.currentText())
            self.address.setText("Error loading camera")
            self.total_records.setText("0")

    def updateLog(self):
        self.violation_list.clear()
        rows = self.database.get_violations_from_cam(str(self.cam_selector.currentText()))
        for row in rows:
            widget = ViolationItem()
            widget.setData(row)
            item = QListWidgetItem(self.violation_list)
            item.setSizeHint(widget.sizeHint())
            self.violation_list.addItem(item)
            self.violation_list.setItemWidget(item, widget)
    # Add this method after the existing methods
    def refreshCameraLists(self):
        """Refresh camera group and camera lists after adding new camera"""
        try:
            # Refresh camera groups
            cam_groups = self.database.get_cam_group_list()
            self.cam_clear_gaurd = True
            self.camera_group.clear()
            self.camera_group.addItems(name for name in cam_groups)
            self.cam_clear_gaurd = False
            
            # Refresh cameras in current group
            cams = self.database.get_cam_list(self.camera_group.currentText())
            self.cam_clear_gaurd = True
            self.cam_selector.clear()
            self.cam_selector.addItems(name for name, location, feed in cams)
            self.cam_selector.setCurrentIndex(0)
            self.cam_clear_gaurd = False
            
            # Update camera info
            self.updateCamInfo()
            self.updateLog()
            
            print("Camera lists refreshed successfully")
            
        except Exception as e:
            print(f"Error refreshing camera lists: {e}")

    @QtCore.pyqtSlot()
    def refresh(self):
        self.updateCamInfo()
        self.updateLog()

    @QtCore.pyqtSlot()
    def search(self):
        from SearchWindow import SearchWindow
        SearchWindow(self.search_result, parent=self).show()

    @QtCore.pyqtSlot()
    def clear(self):
        prompt = QMessageBox.question(self, '', "Are you sure to reset all the values?", QMessageBox.Yes | QMessageBox.No)
        if prompt == QMessageBox.Yes:
            self.database.clear_cam_log()
            self.updateLog()

    def toQImage(self, raw_img):
        img = raw_img.copy()
        qformat = QImage.Format_RGB888
        if len(img.shape) == 3 and img.shape[2] == 4:
            qformat = QImage.Format_RGBA8888

        outImg = QImage(img.tobytes(), img.shape[1], img.shape[0], img.strides[0], qformat)
        return outImg.rgbSwapped()

    @QtCore.pyqtSlot()
    def camChanged(self):
        if not self.cam_clear_gaurd:
            self.updateCamInfo()
            self.updateLog()

    @QtCore.pyqtSlot()
    def camGroupChanged(self):
        cams = self.database.get_cam_list(self.camera_group.currentText())
        self.cam_clear_gaurd = True
        self.cam_selector.clear()
        self.cam_selector.addItems(name for name, location, feed in cams)
        self.cam_selector.setCurrentIndex(0)
        self.cam_clear_gaurd = False
        self.updateCamInfo()
