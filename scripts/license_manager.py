import json
import re
import webbrowser
from PySide6.QtWidgets import (QDialog, QInputDialog, QLabel, QLineEdit, QMessageBox, QPushButton, QVBoxLayout)
from PySide6.QtCore import Qt
from PySide6.QtGui import QIcon


import os
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
import base64

import requests

from scripts.constants import (
    APP_PHOTO, EMAIL_ID_FILE, LICENSE_FILE, LICENSE_MESSAGE, LICENSE_MESSAGE_FILE,
    TNR_BMTB_SERVER,  logging,
    APP_NAME, read_json_file,
    get_device_id,
    ID_FILE, PUBLIC_KEY,
    write_json_file)
from scripts.utils import connected_to_server
from scripts import Settings

USER_APP_ID = get_device_id(ID_FILE)


class LicenseManager:
    def __init__(self, master=None) -> None:
        """Managing all license related things. 
        This classed is called in the Notes app.
        """
        self.master = master

        self.license_file = LICENSE_FILE
        self.public_key = PUBLIC_KEY

        self.license_message = LICENSE_MESSAGE
        self.settings_manager = Settings()

        self.is_premium = False
        self.license_data = None
        self.license_key = None

        # Even if there's an error,
        # This would wake it up.

    def load_and_validate_license(self):
        """Never raises: a bad licence means the free tier, not a blocked app."""
        self.is_premium = False
        if not self.license_file.exists():
            logging.info("No license file.")
            return False
        try:
            data = read_json_file(self.license_file)
            self.license_data, self.license_key = self.parse_license(data)
            if self.verify_signature(self.license_data, self.license_key):
                return True
        except Exception as e:
            logging.error(f"License file unreadable: {e}")
        try:  # keep the rejected file, it may be needed for support
            os.replace(self.license_file, f"{self.license_file}.rejected")
        except OSError as e:
            logging.error(f"Could not set the license file aside: {e}")
        self.license_key = self.settings_manager.user_license_key or ""
        self.license_data = self.settings_manager.user_license_data or ""
        return self.verify_signature(self.license_data, self.license_key)

    def activate_license(self, license_data, license_key):
        """Called ONLY when user enters key """
        if self.verify_signature(license_data, license_key):
            self.license_data = license_data
            self.license_key = license_key
            self.is_premium = True
            write_json_file(self.license_file, self.format_license(
                license_data, license_key))

            # store in reg too
            self.settings_manager.user_license_key = license_key
            self.settings_manager.user_license_data = license_data

            logging.info("Saved license to file and reg.")
            QMessageBox.information(None,
                                    "Success", "License activated successfully! "
                                    "You are now a premium user.")
            logging.info("Premium mode on.")
            return True
        else:
            return False  # a rejected entry leaves an active license alone

    def is_premium_user(self):
        return self.is_premium

    def verify_signature(self, license_data, license_key):
        """This is a silent function 
        as opposed to  `activate_license(...)`"""
        try:
            public_key = serialization.load_pem_public_key(
                self.public_key.encode())

            # Encode and hash the license data
            license_bytes = license_data.encode()
            signature = base64.b64decode(license_key)

            public_key.verify(  # type: ignore
                signature,
                license_bytes,
                padding.PKCS1v15(),  # type: ignore
                hashes.SHA256()  # type: ignore
            )

            # ✅ Now confirm it’s for this specific machine
            data = json.loads(license_data)
            if data.get("device_id") != USER_APP_ID:
                logging.error("License used on unauthorized device.")
                return False

            logging.info("License verified and bound to this device.")
            self.is_premium = True
            return True
        except Exception as e:
            logging.error(f"License verification failed: {e}")
            return False

    # Formatting
    def format_license(self, license_data, license_key):
        return {
            "license_data": license_data,
            "license_key": license_key
        }

    def parse_license(self, data):
        """TODO: decrypt data"""
        license_dict = data if isinstance(data, dict) else json.loads(data)
        return license_dict["license_data"], license_dict["license_key"]

    # --- Link and license acquisition ---

    def _show_license_window(self):
        """Display modal license entry window"""
        self.license_window = window = QDialog(self.master)
        window.setWindowIcon(QIcon(str(APP_PHOTO)))
        window.setWindowTitle(f"Activate {APP_NAME}")
        window.setMinimumWidth(480)

        self.mainlayout = layout = QVBoxLayout(window)
        layout.setContentsMargins(32, 28, 32, 24)
        layout.setSpacing(8)

        def label(text, name=""):
            widget = QLabel(text)
            widget.setObjectName(name)
            widget.setTextFormat(Qt.PlainText)  # the message can come from the server
            widget.setWordWrap(True)
            layout.addWidget(widget)
            return widget

        def field(text):
            label(text)
            box = QLineEdit()
            box.setAccessibleName(text)
            layout.addWidget(box)
            return box

        def button(text, slot):
            widget = QPushButton(text)
            widget.setAutoDefault(False)
            widget.clicked.connect(slot)
            layout.addWidget(widget)
            return widget

        if self.is_premium:
            label("License active", "heading")
            label("The full version is unlocked on this computer.")
            button("Close", window.accept).setDefault(True)
        else:
            label(f"Activate {APP_NAME}", "heading")
            label(self.license_message.strip())
            self.purchase_button = button("Purchase a license", self.initiate_payment)
            data_entry = field("License data")
            key_entry = field("License key")
            self.status = label("", "error")
            activate = button("Activate", lambda: self.__submit_license(
                key_entry.text(), data_entry.text()))
            activate.setDefault(True)
            button("Not now", window.reject)

        window.exec()
        window.deleteLater()

    def __ask_email(self):
        """The stored email, or ask for one. Returns "" if cancelled.
        Paystack needs a valid address."""
        if os.path.exists(EMAIL_ID_FILE):
            try:
                return read_json_file(EMAIL_ID_FILE)["user_email"]
            except Exception:
                logging.error("Stored email unreadable; asking again.")
        prompt = "Email for the payment receipt. It is saved on this computer."
        while True:
            email, ok = QInputDialog.getText(
                self.license_window, "Email required for payment", prompt)
            if not ok:
                return ""
            email = email.strip()
            if re.match(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$", email):
                write_json_file(EMAIL_ID_FILE, {"user_email": email})
                return email
            prompt = "That is not a valid email address. Try again."

    def server_ping_and_price_get(self):
        """the way to do that is to occasionally delete the file"""
        # Wake up our server
        

        try:
            connected_to_server(TNR_BMTB_SERVER+"/ping")
        except Exception as e:
            logging.error(
                "While waking up server, something"
                f" Happened: {e}")

        # check for the number of opens and remove after every 2 app opens
        if self.settings_manager.number_of_opens % 2 == 0:
            if (LICENSE_MESSAGE_FILE.exists()):
                os.remove(LICENSE_MESSAGE_FILE)
        try:
            if (not LICENSE_MESSAGE_FILE.exists()):
                if not connected_to_server(TNR_BMTB_SERVER):
                    resp = requests.get(
                        f"{TNR_BMTB_SERVER}/licenseinfo").json()
                    # print(resp)
                    write_json_file(LICENSE_MESSAGE_FILE, dict(resp))

            lm = read_json_file(LICENSE_MESSAGE_FILE)[
                'license_message']

            if lm.strip():
                self.license_message = lm
                return
        except Exception as e:
            logging.error(f"update_license_message: {e}")
            self.license_message = LICENSE_MESSAGE
            pass

    def __initiate_payment(self, email):
        """Ask the server for a payment page and show a button that opens it."""
        try:
            # the server can take a while to wake; never wait for ever
            resp = requests.post(
                f"{TNR_BMTB_SERVER}/payment", timeout=60,
                json={"app_name": APP_NAME, "email": email,
                      "device_id": USER_APP_ID})
            link = str(resp.json()["data"]["authorization_url"])
            if not link.startswith("https://"):
                raise ValueError("payment link is not https")
        except Exception as e:
            logging.error(f"Error during payment processing: {type(e).__name__}")
            self._update_status("Payment could not be started. Check your "
                                "connection and try again.")
            self.purchase_button.setEnabled(True)
            return
        open_button = QPushButton("Open payment page")
        open_button.setAutoDefault(False)
        open_button.setToolTip(link)
        open_button.clicked.connect(lambda: webbrowser.open_new_tab(link))
        self.mainlayout.insertWidget(
            self.mainlayout.indexOf(self.purchase_button) + 1, open_button)
        self._update_status("Open the payment page to finish in your browser.")

    def _update_status(self, msg):
        self.status.setText(msg)

    def initiate_payment(self):
        """Start freemium registration/payment flow"""
        email = self.__ask_email()
        if email:
            self.purchase_button.setEnabled(False)
            self._update_status("Contacting the payment server…")
            self.status.repaint()
            self.__initiate_payment(email)

    def __submit_license(self, license_key, license_data):
        """A wrong or missing value is reported in the window, which stays open."""
        if not license_data or not license_key:
            self._update_status("Enter both the license data and the license key.")
        elif self.activate_license(str(license_data), str(license_key)):
            self.license_window.accept()
        else:
            self._update_status("That license is not valid for this computer.")
