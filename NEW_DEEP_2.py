import streamlit as st
from fpdf import FPDF
import pandas as pd
from num2words import num2words
import datetime
import io
from PIL import Image
import os
from fpdf import FPDF, HTMLMixin
import textwrap
import html as _html 
import json
import requests  # Add this import for downloading from GitHub

# GitHub Configuration - FIXED URLs
LOGO_URL = "https://raw.githubusercontent.com/cmisales26/purchase-order-dashboard/main/logo_final.jpg"
STAMP_URL = "https://raw.githubusercontent.com/cmisales26/purchase-order-dashboard/main/stamp.jpg"

import time

# --- Global Data and Configuration ---
# Product catalog is now loaded from products.json (same pattern as vendor.json and endusers.json)

# Load data from JSON files with BETTER CACHE CONTROL
@st.cache_data(ttl=1)  # Cache for only 1 second - updates immediately
def load_json_data(filename, default_data=None):
    """Load data from JSON file with BETTER caching and error handling"""
    try:
        # Add timestamp to force cache refresh
        timestamp = time.time()
        
        # Get the absolute path to ensure we're reading the right file
        current_dir = os.path.dirname(os.path.abspath(__file__))
        file_path = os.path.join(current_dir, filename)
        
        with open(file_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        
        return data
        
    except FileNotFoundError:
        st.sidebar.warning(f"⚠️ {filename} not found. Using empty database.")
        return default_data or {}
    except json.JSONDecodeError as e:
        st.sidebar.error(f"❌ Error reading {filename}: {e}. Using empty database.")
        return default_data or {}
    except Exception as e:
        st.sidebar.error(f"❌ Unexpected error reading {filename}: {e}. Using empty database.")
        return default_data or {}

# Load vendor, end user, and product databases
VENDOR_DATABASE = load_json_data('vendor.json')
END_USER_DATABASE = load_json_data('endusers.json')
PRODUCT_CATALOG = load_json_data('products.json')

# Debug: Print what's loaded
print("=" * 50)
print(f"DEBUG: Loaded {len(VENDOR_DATABASE)} vendors from vendor.json")
print(f"DEBUG: Loaded {len(END_USER_DATABASE)} end users from endusers.json")
print(f"DEBUG: Loaded {len(PRODUCT_CATALOG)} products from products.json")
print("=" * 50)

# Sales Person Mapping - ONLY ONE DEFINITION
SALES_PERSON_MAPPING = {
    "CP": {"name": "Chirag Prajapati", "email": "chirag@cminfotech.com", "mobile": "+91 87339 15721","designation": "Founder"},
    "HP": {"name": "Hiral Patel", "email": "hiral@cminfotech.com", "mobile": "+91 95581 15721","designation": "Inside Sales Executive"},
    "KP": {"name": "Khushi Patel", "email": "khushi@cminfotech.com", "mobile": "+91 97241 15721","designation": "Inside Sales Executive"},
    "JL": {"name": "Jayesh Limbachiya", "email": " jayesh@cminfotech.com", "mobile": "+91 70961 15721","designation": "Sales Manager"},
    "DP": {"name": "Digvijaysinh Parmar", "email": "digvijay@cminfotech.com", "mobile": "+91 87992 65721","designation": "Business Development Manager"}
}

# --- Helper: Get contacts from a database entry (supports old & new format) ---
def get_contacts_list(entry_data):
    """Get contacts array from an entry, handling both old and new formats."""
    if "contacts" in entry_data:
        return entry_data["contacts"]
    # Backward compatibility: old format with single contact/mobile/email
    contact = entry_data.get("contact", "").strip()
    mobile = entry_data.get("mobile", "").strip()
    email = entry_data.get("email", "").strip()
    if contact or mobile or email:
        return [{"name": contact, "mobile": mobile, "email": email}]
    return []

def get_contact_dropdown_options(contacts_list):
    """Get contact names for a secondary dropdown."""
    if not contacts_list:
        return ["No contacts available"]
    return [c.get("name", "Unknown") for c in contacts_list]

# --- Helper Functions for Vendor Management ---
def get_vendor_dropdown_options():
    """Get vendor names for dropdown"""
    try:
        vendor_count = len(VENDOR_DATABASE)
        return ["Select Vendor"] + list(VENDOR_DATABASE.keys())
    except Exception as e:
        st.sidebar.error(f"Error getting vendor options: {e}")
        return ["Select Vendor"]

def update_vendor_fields(selected_vendor, contact_index=0):
    """Update session state with vendor details when vendor is selected"""
    if selected_vendor and selected_vendor != "Select Vendor":
        vendor_data = VENDOR_DATABASE.get(selected_vendor, {})
        contacts = get_contacts_list(vendor_data)
        
        st.session_state.po_vendor_name = selected_vendor
        st.session_state.po_vendor_address = vendor_data.get("address", "")
        # GST, PAN, MSME are CM Infotech's own info - do not overwrite with vendor data
        # st.session_state.po_gst_no = vendor_data.get("gst_no", "")
        # st.session_state.po_pan_no = vendor_data.get("pan_no", "")
        # st.session_state.po_msme_no = vendor_data.get("msme_no", "")
        
        # Set contact fields from selected contact
        if contacts and contact_index < len(contacts):
            selected_contact = contacts[contact_index]
            st.session_state.po_vendor_contact = selected_contact.get("name", "")
            st.session_state.po_vendor_mobile = selected_contact.get("mobile", "")
        else:
            st.session_state.po_vendor_contact = ""
            st.session_state.po_vendor_mobile = ""

# --- Helper Functions for End User Management ---
def get_enduser_dropdown_options():
    """Get end user names for dropdown"""
    return ["Select End User"] + list(END_USER_DATABASE.keys())

def update_enduser_fields(selected_enduser, contact_index=0):
    """Update session state with end user details when end user is selected"""
    if selected_enduser and selected_enduser != "Select End User":
        enduser_data = END_USER_DATABASE.get(selected_enduser, {})
        contacts = get_contacts_list(enduser_data)
        
        st.session_state.po_end_company = selected_enduser
        st.session_state.po_end_address = enduser_data.get("address", "")
        st.session_state.po_end_gst_no = enduser_data.get("gst_no", "")
        
        # Set contact fields from selected contact
        if contacts and contact_index < len(contacts):
            selected_contact = contacts[contact_index]
            st.session_state.po_end_person = selected_contact.get("name", "")
            st.session_state.po_end_mobile = selected_contact.get("mobile", "")
            st.session_state.po_end_email = selected_contact.get("email", "")
        else:
            st.session_state.po_end_person = ""
            st.session_state.po_end_mobile = ""
            st.session_state.po_end_email = ""


# --- Helper Functions for Quotation and PO ---
def get_current_quarter():
    """Get current quarter (Q1, Q2, Q3, Q4) based on current month"""
    month = datetime.datetime.now().month
    if month in [4, 5, 6]:
        return "Q1"
    elif month in [7, 8, 9]:
        return "Q2"
    elif month in [10, 11, 12]:
        return "Q3"
    else:
        return "Q4"

import os

# Simple file-based counter for PO sequence
PO_COUNTER_FILE = "po_counter.txt"

def get_next_po_sequence():
    """Simple file-based PO sequence counter"""
    try:
        # Read current number from file
        if os.path.exists(PO_COUNTER_FILE):
            with open(PO_COUNTER_FILE, 'r') as f:
                current = int(f.read().strip())
        else:
            current = 0
    except:
        current = 0
    
    # Increment
    next_seq = current + 1
    
    # Save the new number back to file
    with open(PO_COUNTER_FILE, 'w') as f:
        f.write(str(next_seq))
    
    return next_seq

def get_current_po_sequence():
    """Get current PO sequence without incrementing"""
    try:
        if os.path.exists(PO_COUNTER_FILE):
            with open(PO_COUNTER_FILE, 'r') as f:
                return int(f.read().strip())
    except:
        pass
    return 1


def parse_po_number(po_number):
    """Parse PO number to extract components"""
    try:
        parts = po_number.split('/')
        if len(parts) >= 4:
            prefix = parts[0]  # C
            sales_person = parts[1]  # CP, DP, HP, KP
            year = parts[2]  # 2025
            quarter_sequence = parts[3]  # Q4_001
            quarter = quarter_sequence.split('_')[0]  # Q4
            sequence = quarter_sequence.split('_')[1] if '_' in quarter_sequence else "001"  # 001, 002, etc.
            return prefix, sales_person, year, quarter, sequence
    except:
        pass
    return "CMI", "CP", str(datetime.datetime.now().year), get_current_quarter(), "001"

def generate_po_number(sales_person, sequence_number):
    """Generate PO number with current quarter and sequence"""
    current_date = datetime.datetime.now()
    quarter = get_current_quarter()
    year = str(current_date.year)
    sequence = f"{sequence_number:03d}"
    
    return f"CMI/{sales_person}/{year}/{quarter}_{sequence}"

def get_next_sequence_number_po(po_number):
    """Extract and increment sequence number from PO number"""
    try:
        parts = po_number.split('_')
        if len(parts) > 1:
            sequence = parts[-1]
            return int(sequence) + 1
    except:
        pass
    return 1
import os

# Simple file-based counter for quotations
QUOTATION_COUNTER_FILE = "quotation_counter.txt"

def get_next_quotation_sequence():
    """Simple file-based sequence counter"""
    try:
        # Read current number from file
        if os.path.exists(QUOTATION_COUNTER_FILE):
            with open(QUOTATION_COUNTER_FILE, 'r') as f:
                current = int(f.read().strip())
        else:
            current = 0
    except:
        current = 0
    
    # Increment
    next_seq = current + 1
    
    # Save the new number back to file
    with open(QUOTATION_COUNTER_FILE, 'w') as f:
        f.write(str(next_seq))
    
    return next_seq

def get_current_quotation_sequence():
    """Get current sequence without incrementing"""
    try:
        if os.path.exists(QUOTATION_COUNTER_FILE):
            with open(QUOTATION_COUNTER_FILE, 'r') as f:
                return int(f.read().strip())
    except:
        pass
    return 1


def parse_quotation_number(quotation_number):
    """Parse quotation number to extract components"""
    try:
        parts = quotation_number.split('/')
        if len(parts) >= 5:
            prefix = parts[0]  # CMI
            sales_person = parts[1]  # DP, CP, HP, KP
            quarter = parts[2]  # Q1, Q2, Q3, Q4
            date_part = parts[3]  # DD-MM-YYYY
            year_range = parts[4].split('_')[0]  # 2025-2026
            sequence = parts[4].split('_')[1] if '_' in parts[4] else "001"  # 001, 002, etc.
            return prefix, sales_person, quarter, date_part, year_range, sequence
    except:
        pass
    return "CMI", "DP", get_current_quarter(), datetime.datetime.now().strftime("%d-%m-%Y"), f"{datetime.datetime.now().year}-{datetime.datetime.now().year+1}", "001"

def generate_quotation_number(sales_person, sequence_number):
    """Generate quotation number with current quarter and sequence"""
    current_date = datetime.datetime.now()
    quarter = get_current_quarter()
    year_range = f"{current_date.year}-{current_date.year+1}"
    sequence = f"{sequence_number:03d}"
    
    return f"CMI/{sales_person}/{quarter}/{current_date.strftime('%d-%m-%Y')}/{year_range}_{sequence}"

# --- Add this function with other helper functions ---
def calculate_quotation_totals(products):
    """Calculate quotation totals with round-off like PO generator.
    When a product has use_special_price=True, GST and per-unit price
    are calculated on the special_price instead of the basic price."""
    products_total = 0
    total_base = 0
    total_gst = 0
    for p in products:
        # Determine effective price for GST/total calculation
        if p.get("use_special_price") and p.get("special_price", 0) > 0:
            effective_price = p["special_price"]
        else:
            effective_price = p["basic"]
        gst_amt = effective_price * p["gst_percent"] / 100
        per_unit_price = effective_price + gst_amt
        total = per_unit_price * p["qty"]
        products_total += total
        total_base += effective_price * p["qty"]
        total_gst += gst_amt * p["qty"]

    # Calculate round off to make final amount whole number (like PO)
    rounded_total = round(products_total)
    round_off = rounded_total - products_total
    
    return {
        "total_base": total_base,
        "total_gst": total_gst,
        "grand_total_unrounded": products_total,
        "grand_total": rounded_total,
        "round_off": round_off
    }

def get_next_sequence_number(quotation_number):
    """Extract and increment sequence number from quotation number"""
    try:
        parts = quotation_number.split('_')
        if len(parts) > 1:
            sequence = parts[-1]
            return int(sequence) + 1
    except:
        pass
    return 1


import os

# Simple file-based counter for Invoice sequence
INVOICE_COUNTER_FILE = "invoice_counter.txt"

def get_next_invoice_sequence():
    """Simple file-based Invoice sequence counter"""
    try:
        # Read current number from file
        if os.path.exists(INVOICE_COUNTER_FILE):
            with open(INVOICE_COUNTER_FILE, 'r') as f:
                current = int(f.read().strip())
        else:
            current = 0
    except:
        current = 0
    
    # Increment
    next_seq = current + 1
    
    # Save the new number back to file
    with open(INVOICE_COUNTER_FILE, 'w') as f:
        f.write(str(next_seq))
    
    return next_seq

def get_current_invoice_sequence():
    """Get current Invoice sequence without incrementing"""
    try:
        if os.path.exists(INVOICE_COUNTER_FILE):
            with open(INVOICE_COUNTER_FILE, 'r') as f:
                return int(f.read().strip())
    except:
        pass
    return 1



# --- Helper Functions for Invoice ---
# --- Helper Functions for Invoice ---
def parse_invoice_number(invoice_number):
    """Parse invoice number to extract components - COMPATIBLE WITH EXISTING FORMAT"""
    try:
        parts = invoice_number.split('/')
        if len(parts) >= 4:
            prefix = parts[0]  # CMI
            year_range = parts[1]  # 25-26
            quarter = parts[2]  # Q3
            sequence = parts[3]  # 01, 02, etc.
            return prefix, year_range, quarter, sequence
    except:
        pass
    return "CMI", f"{str(datetime.datetime.now().year)[2:]}-{str(datetime.datetime.now().year + 1)[2:]}", get_current_quarter(), "01"

def generate_invoice_number(sequence_number):
    """Generate invoice number - KEEP EXISTING FORMAT"""
    current_date = datetime.datetime.now()
    quarter = get_current_quarter()
    year_range = f"{str(current_date.year)[2:]}-{str(current_date.year + 1)[2:]}"
    sequence = f"{sequence_number:02d}"
    
    return f"CMI/{year_range}/{quarter}/{sequence}"

def get_next_sequence_number_invoice(invoice_number):
    """Extract and increment sequence number from invoice number"""
    try:
        parts = invoice_number.split('/')
        if len(parts) >= 4:
            sequence = parts[3]
            return int(sequence) + 1
    except:
        pass
    return get_next_invoice_sequence()  # Use your existing counter

# --- PDF Class for Two-Page Quotation (Matching Demo Format) ---
class QUOTATION_PDF(FPDF):
    def __init__(self, quotation_number="Q-N/A", quotation_date="Date N/A", sales_person_code="CP"):
        super().__init__()
        self.set_auto_page_break(auto=True, margin=15)
        self.set_left_margin(15)
        self.set_right_margin(15)
        self.quotation_number = quotation_number
        self.quotation_date = quotation_date
        self.sales_person_code = sales_person_code
        font_dir = os.path.join(os.path.dirname(__file__), "fonts")
        try:
            self.add_font("Calibri", "", os.path.join(font_dir, "calibri.ttf"), uni=True)
            self.add_font("Calibri", "B", os.path.join(font_dir, "calibrib.ttf"), uni=True)
            self.add_font("Calibri", "I", os.path.join(font_dir, "calibrii.ttf"), uni=True)
            self.add_font("Calibri", "BI", os.path.join(font_dir, "calibriz.ttf"), uni=True)
            self.default_font = "Calibri"
        except:
            self.default_font = "Helvetica"
        
    def sanitize_text(self, text):
        try:
            return text.encode('latin-1', 'ignore').decode('latin-1')
        except:
            return text

    def header(self):
        # Logo placement (top right) - FIXED
        if hasattr(self, 'logo_path') and self.logo_path and os.path.exists(self.logo_path):
            try:
                self.image(self.logo_path, x=155, y=8, w=50)
            except:
                # If image fails, show placeholder
                self.set_font(self.default_font, "B", 10)
                self.set_xy(150, 8)
                self.cell(40, 5, "[LOGO]", border=0, align="C")
            
        # Main Title (Centered)
        self.set_font(self.default_font, "B", 16)
        self.set_y(15)
        self.ln(5)

    def footer(self):
        # Position from bottom (same as invoice)
        self.set_y(-12)
        
        # Horizontal line
        # self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        # self.ln(2)
        
        # Footer content - Computer generated text
        # self.set_font("Helvetica", "I", 10)
        # self.cell(0, 4, "This is a Computer Generated Quotation", ln=True, align="C")
        
        # Company address
        self.set_font("Helvetica", "", 10)
        self.cell(0, 4, "E/402, Ganesh Glory 11, Near BSNL Office, Jagatpur - Chenpur Road, Jagatpur Village, Ahmedabad - 382481", ln=True, align="C")
        
        # Clickable contact info (same as invoice)
        self.set_font("Helvetica", "U", 10)
        self.set_text_color(0, 0, 255)  # Blue for links
        
        email1 = "info@cminfotech.com"
        phone_number = "+91 873 391 5721"
        website = "www.cminfotech.com"
        
        # Center the contact information
        contact_text = f"{email1} | {phone_number} | {website}"
        contact_width = self.get_string_width(contact_text)
        x_contact = (self.w - contact_width) / 2
        
        self.set_x(x_contact)
        self.cell(self.get_string_width(email1), 4, email1, link=f"mailto:{email1}")
        self.set_x(x_contact + self.get_string_width(email1) + self.get_string_width(" | "))
        self.cell(self.get_string_width(phone_number), 4, phone_number, link=f"tel:{phone_number}")
        self.set_x(x_contact + self.get_string_width(email1) + self.get_string_width(" | ") + self.get_string_width(phone_number) + self.get_string_width(" | "))
        self.cell(self.get_string_width(website), 4, website, link="https://www.cminfotech.com/")
        
        self.set_text_color(0, 0, 0)

    # def footer(self):
    #     self.set_y(-18)
    #     self.set_font(self.default_font, "", 10)
    #     self.cell(0, 4, "E/402, Ganesh Glory 11, Near BSNL Office, Jagatpur - Chenpur Road, Jagatpur Village, Ahmedabad - 382481", ln=True, align="C")
        
    #     # Make footer emails and phone clickable - FIXED OVERLAP
    #     self.set_text_color(0, 0, 255)  # Blue color for links
        
    #     # Website link
    #     # self.cell(0, 4, "www.cminfotech.com", ln=True, align="C", link="https://www.cminfotech.com/")
        
    #     # Email and phone on same line - FIXED
    #     self.set_font(self.default_font, "U", 10)
    #     email_text = " info@cminfotech.com "
    #     phone_text = " +91 873 391 5721"
        
    #     # Calculate positions for proper alignment
    #     page_width = self.w - 2 * self.l_margin
    #     email_width = self.get_string_width(email_text)
    #     phone_width = self.get_string_width(phone_text)
    #     separator_width = self.get_string_width(" | ")
        
    #     total_width = email_width + separator_width + phone_width
    #     start_x = (page_width - total_width) / 2 + self.l_margin
        
    #     self.set_x(start_x)
    #     self.cell(email_width, 4, email_text, ln=0, link=f"mailto:{email_text}")
    #     self.cell(separator_width, 4, " | ", ln=0)
    #     self.cell(phone_width, 4, phone_text, ln=True, link=f"tel:{phone_text.replace(' ', '').replace('+', '')}")

    #     self.cell(0, 4, "www.cminfotech.com", ln=True, align="C", link="https://www.cminfotech.com/")
        
    #     self.set_text_color(0, 0, 0)  # Reset to black

def add_clickable_email(pdf, email, label="Email: "):
    """Add clickable email with label - FIXED OVERLAP"""
    pdf.set_font(pdf.default_font, "B", 12)
    label_width = pdf.get_string_width(label)
    pdf.cell(label_width, 4, label, ln=0)
    
    pdf.set_text_color(0, 0, 255)  # Blue for clickable
    pdf.set_font(pdf.default_font, "", 12)
    pdf.cell(0, 4, email, ln=True, link=f"mailto:{email}")
    pdf.set_text_color(0, 0, 0)  # Reset to black

def add_clickable_phone(pdf, phone, label="Mobile: "):
    """Add clickable phone number with label - FIXED OVERLAP"""
    pdf.set_font(pdf.default_font, "B", 12)
    label_width = pdf.get_string_width(label)
    pdf.cell(label_width, 4, label, ln=0)
    
    pdf.set_text_color(0, 0, 255)  # Blue for clickable
    pdf.set_font(pdf.default_font, "", 12)
    # Remove spaces and + for tel link
    tel_number = phone.replace(' ', '').replace('+', '')
    pdf.cell(0, 4, phone, ln=True, link=f"tel:{tel_number}")
    pdf.set_text_color(0, 0, 0)  # Reset to black

def add_page_one_intro(pdf, data):
    # Reference Number & Date (Top Right)
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.set_y(35)
    pdf.cell(0, 5, f"REF NO.: {data['quotation_number']}", ln=True, align="L")
    pdf.cell(0, 5, f"Date: {data['quotation_date']}", ln=True, align="L")
    pdf.ln(5)

    # Recipient Details
    pdf.set_font(pdf.default_font, "", 12)
    pdf.cell(0, 5, "To,", ln=True)
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.cell(0, 6, pdf.sanitize_text(data['vendor_name']), ln=True)
    pdf.set_font(pdf.default_font, "", 12)
    
    # Address handling
    pdf.multi_cell(94, 4, pdf.sanitize_text(data['vendor_address']))
    
    pdf.ln(3)
    
    # Clickable Email
    if data.get('vendor_email'):
        add_clickable_email(pdf, data['vendor_email'])
        
    pdf.ln(1)
    # Clickable Mobile
    if data.get('vendor_mobile'):
        add_clickable_phone(pdf, data['vendor_mobile'])
    
    pdf.set_font(pdf.default_font, "BU", 12)
    pdf.cell(0, 5, f"Kind Attention :- {pdf.sanitize_text(data['vendor_contact'])}", align="C", ln=True)
    pdf.ln(5)

    # Subject Line
    pdf.set_font(pdf.default_font, "BU", 12)
    pdf.cell(0, 6, f"Subject :- {pdf.sanitize_text(data['subject'])}", ln=True)
    pdf.ln(8)  # Increased spacing

    # Write the user's custom intro paragraph
    intro_text = pdf.sanitize_text(data.get("intro_paragraph", ""))
    if intro_text:
        write_simple_justified_paragraph(pdf, intro_text)

    # Fixed company introduction paragraphs - USE THE SIMPLE VERSION
    fixed_paragraphs = [
        "Enclosed please find our Quotation for your information and necessary action. You're electing CM Infotech's proposal; your company is assured of our pledge to provide immediate and long-term operational advantages.",
        
        "CMI (CM INFOTECH) is now one of the leading IT solution providers in India, serving more than 1,000 subscribers across the India in Architecture, Construction, Geospatial, Infrastructure, Manufacturing, Multimedia and Graphic Solutions.",
        
        "Our partnership with Autodesk, GstarCAD, Grabert, CMS Intellicad, ZWCAD, Etabs, Trimble, Bentley, Solidworks, Solid Edge, Bluebeam, Adobe, Microsoft, Corel, Chaos, Nitro, Tally Quick Heal and many more brings in India the best solutions for design, construction and manufacturing. We are committed to making each of our clients successful with their design technology.",
        
        "As one of our privileged customers, we look forward to having you take part in our journey as we keep our eye on the future, where we will unleash ideas to create a better world!"
    ]

    for paragraph in fixed_paragraphs:
        write_simple_justified_paragraph(pdf, paragraph)
        pdf.ln(3)  # Add space between paragraphs

    # Contact Information - MAKE SURE WE HAVE ENOUGH SPACE
    # Check if we need a new page
    if pdf.get_y() > 220:  # If we're too low on the page
        pdf.add_page()
    
    pdf.set_font(pdf.default_font, "", 12)
    pdf.set_text_color(0, 0, 0)

    # Normal text - make sure it's complete
    contact_text = "Please revert back to us, if you need any clarification / information at the below mentioned address or email at "
    pdf.write(5, contact_text)

    # Get sales person info dynamically
    sales_person_code = data.get('sales_person_code', 'DP')
    sales_person_info = SALES_PERSON_MAPPING.get(sales_person_code, SALES_PERSON_MAPPING['DP'])
    
    # Email clickable - DYNAMIC from sales person
    pdf.set_text_color(0, 0, 255)
    pdf.set_font(pdf.default_font, "U", 12)
    pdf.write(5, sales_person_info["email"], link=f"mailto:{sales_person_info['email']}")

    # Back to normal for separator + Mobile:
    pdf.set_text_color(0, 0, 0)
    pdf.set_font(pdf.default_font, "", 12)
    pdf.write(5, "  Mobile: ")

    # Mobile clickable - DYNAMIC from sales person
    pdf.set_text_color(0, 0, 255)
    pdf.set_font(pdf.default_font, "U", 12)
    pdf.write(5, sales_person_info["mobile"], link=f"tel:{sales_person_info['mobile'].replace(' ', '').replace('+', '')}")

    pdf.ln(10)  # Add space after contact info
    pdf.set_text_color(0, 0, 0)
    # Continue with the rest of your contact information...
    pdf.set_font(pdf.default_font, "", 12)
    pdf.cell(0, 4, "For more information, please visit our web site & Social Media :-", ln=True)
    pdf.set_font(pdf.default_font, "", 12)
    
    # Clickable website - RIGHT ALIGNED
    pdf.set_font(pdf.default_font, "U", 12)
    pdf.set_text_color(0, 0, 255)

    # Calculate the width needed for the longest link
    links = [
        "https://www.cminfotech.com/",
        "https://www.linkedin.com/", 
        "https://wa.me/918733915721",
        "https://www.facebook.com/",
        "https://www.instagram.com/"
    ]

    # Get the maximum width
    max_link_width = max(pdf.get_string_width(link) for link in links)

    # Set right margin position
    right_margin = pdf.w - pdf.r_margin

    # Print each link aligned to the right
    for link in links:
        # Calculate x position to right-align
        x_position = right_margin - max_link_width
        pdf.set_x(x_position)
        pdf.cell(max_link_width, 4, link, ln=True, link=link)

    pdf.set_text_color(0, 0, 0)

def write_simple_justified_paragraph(pdf, text):
    """Ultra-simple justified paragraphs using multi_cell"""
    pdf.set_font(pdf.default_font, "", 12)
    pdf.set_text_color(0, 0, 0)
    
    paragraphs = text.split('\n')
    
    for paragraph in paragraphs:
        paragraph = paragraph.strip()
        if paragraph:
            # Use multi_cell with justification
            pdf.multi_cell(0, 5, paragraph, align='J')
            pdf.ln(3)

def add_quotation_header(pdf, annexure_text, quotation_text):
    """Add dynamic quotation header with both annexure and title"""
    pdf.set_font(pdf.default_font, "BU", 14)
    pdf.cell(0, 8, annexure_text, ln=True, align="C")
    pdf.set_font(pdf.default_font, "BU", 12)
    pdf.cell(0, 6, quotation_text, ln=True, align="C")
    pdf.ln(5)

def add_page_two_commercials(pdf, data):
    pdf.add_page()
    pdf.ln(6)
    # Use dynamic header function
    annexure_text = data.get('annexure_text', 'Annexure I - Commercials')
    quotation_title = data.get('quotation_title', 'Quotation for Adobe Software')
    
    add_quotation_header(pdf, annexure_text, quotation_title)

    # --- Determine if any product uses special price ---
    has_special_price = data.get('has_special_price', False)

    if has_special_price:
        # WITH Special Price column (7 columns like img 2)
        col_widths = [60, 22, 22, 22, 22, 15, 22]
        headers = ["Description", "Regular\nPrice", "Special Price", "GST Tax\n@ 18%", "Per Unit\nPrice", "Qty.", "Total\n(INR)"]
    else:
        # Original format WITHOUT Special Price column (6 columns like img 1)
        col_widths = [70, 25, 25, 25, 15, 25]
        headers = ["Description", "Regular Price", "GST Tax @ 18%", "Per Unit Price", "Qty.", "Total"]
    
    # Keep content cleanly above the footer (footer starts at pdf.h - 12)
    max_content_y = pdf.h - 18

    def draw_table_header():
        """Draw the commercials table header (reused on continuation pages)."""
        pdf.set_fill_color(220, 220, 220)
        pdf.set_text_color(0, 0, 0)
        pdf.set_font(pdf.default_font, "B", 10)
        header_height = 12  # Fixed height for header row
        header_y = pdf.get_y()
        header_x = pdf.l_margin
        for width, header in zip(col_widths, headers):
            x_pos = header_x
            # Draw filled bordered rectangle for each header cell
            pdf.set_fill_color(220, 220, 220)
            pdf.rect(x_pos, header_y, width, header_height, 'F')
            pdf.rect(x_pos, header_y, width, header_height, 'D')
            # Center text vertically and horizontally
            lines = header.split('\n')
            line_h = 4
            total_text_h = len(lines) * line_h
            start_text_y = header_y + (header_height - total_text_h) / 2
            for li, line in enumerate(lines):
                pdf.set_xy(x_pos, start_text_y + li * line_h)
                pdf.cell(width, line_h, line, border=0, align="C")
            header_x += width
        pdf.set_xy(pdf.l_margin, header_y + header_height)
        pdf.set_font(pdf.default_font, "", 10)

    # Table Header - use multi_cell for proper multi-line header rendering
    draw_table_header()
    
    # Table Rows
    pdf.set_font(pdf.default_font, "", 10)
    grand_total_unrounded = 0.0
    
    for product in data["products"]:
        basic_price = product["basic"]
        qty = product["qty"]
        
        # Determine effective price for calculations
        use_sp = product.get("use_special_price", False) and product.get("special_price", 0) > 0
        special_price = product.get("special_price", 0) if use_sp else 0
        effective_price = special_price if use_sp else basic_price
        
        gst_amount = effective_price * (product.get("gst_percent", 18.0) / 100)
        per_unit_price = effective_price + gst_amount
        total = per_unit_price * qty
        grand_total_unrounded += total
        
        # Description cell (with proper text wrapping)
        desc = product["name"]
        pdf.set_font(pdf.default_font, "", 10)
        
        # Calculate how many lines the description will take
        desc_lines = pdf.multi_cell(col_widths[0], 5, desc, border=0, split_only=True)
        desc_height = max(len(desc_lines) * 5, 6)
        
        # Move to next page cleanly BEFORE splitting a row across pages
        if pdf.get_y() + desc_height > max_content_y:
            pdf.add_page()
            pdf.set_y(30)
            draw_table_header()
        
        # Get current position (after any page break)
        start_y = pdf.get_y()
        pdf.set_xy(pdf.l_margin, start_y)
        
        if has_special_price:
            # --- 7-column layout (with Special Price) ---
            if len(desc_lines) > 1:
                pdf.multi_cell(col_widths[0], 5, desc, border=1)
                current_y = pdf.get_y()
                row_height = max(current_y - start_y, desc_height)
                pdf.set_xy(pdf.l_margin + col_widths[0], start_y)
                pdf.cell(col_widths[1], row_height, f"{basic_price:,.2f}", border=1, align="R")
                pdf.cell(col_widths[2], row_height, f"{special_price:,.2f}" if use_sp else "", border=1, align="R")
                pdf.cell(col_widths[3], row_height, f"{gst_amount:,.2f}", border=1, align="R")
                pdf.cell(col_widths[4], row_height, f"{per_unit_price:,.2f}", border=1, align="R")
                pdf.cell(col_widths[5], row_height, f"{qty:.2f}", border=1, align="C")
                pdf.cell(col_widths[6], row_height, f"{total:,.2f}", border=1, align="R")
                pdf.set_y(current_y)
            else:
                pdf.cell(col_widths[0], 6, desc, border=1)
                pdf.cell(col_widths[1], 6, f"{basic_price:,.2f}", border=1, align="R")
                pdf.cell(col_widths[2], 6, f"{special_price:,.2f}" if use_sp else "", border=1, align="R")
                pdf.cell(col_widths[3], 6, f"{gst_amount:,.2f}", border=1, align="R")
                pdf.cell(col_widths[4], 6, f"{per_unit_price:,.2f}", border=1, align="R")
                pdf.cell(col_widths[5], 6, f"{qty:.2f}", border=1, align="C")
                pdf.cell(col_widths[6], 6, f"{total:,.2f}", border=1, align="R")
                pdf.ln()
        else:
            # --- 6-column layout (original, no Special Price) ---
            if len(desc_lines) > 1:
                pdf.multi_cell(col_widths[0], 5, desc, border=1)
                current_y = pdf.get_y()
                row_height = max(current_y - start_y, desc_height)
                pdf.set_xy(pdf.l_margin + col_widths[0], start_y)
                pdf.cell(col_widths[1], row_height, f"{basic_price:,.2f}", border=1, align="R")
                pdf.cell(col_widths[2], row_height, f"{gst_amount:,.2f}", border=1, align="R")
                pdf.cell(col_widths[3], row_height, f"{per_unit_price:,.2f}", border=1, align="R")
                pdf.cell(col_widths[4], row_height, f"{qty:.0f}", border=1, align="C")
                pdf.cell(col_widths[5], row_height, f"{total:,.2f}", border=1, align="R")
                pdf.set_y(current_y)
            else:
                pdf.cell(col_widths[0], 6, desc, border=1)
                pdf.cell(col_widths[1], 6, f"{basic_price:,.2f}", border=1, align="R")
                pdf.cell(col_widths[2], 6, f"{gst_amount:,.2f}", border=1, align="R")
                pdf.cell(col_widths[3], 6, f"{per_unit_price:,.2f}", border=1, align="R")
                pdf.cell(col_widths[4], 6, f"{qty:.0f}", border=1, align="C")
                pdf.cell(col_widths[5], 6, f"{total:,.2f}", border=1, align="R")
                pdf.ln()

    # Keep Round Off + Final Amount rows together on the same page
    if pdf.get_y() + 14 > max_content_y:
        pdf.add_page()
        pdf.set_y(30)
        draw_table_header()

    # Round Off Row WITH COMMA FORMATTING
    round_off = data.get('round_off', 0.0)
    pdf.set_font(pdf.default_font, "B", 10)
    last_col_width = col_widths[-1]
    summary_width = sum(col_widths[:-1])
    pdf.cell(summary_width, 7, "Round Off", border=1, align="R")
    pdf.cell(last_col_width, 7, f"{round_off:,.2f}", border=1, align="R")
    pdf.ln()

    # Grand Total Row - WITH COMMA FORMATTING
    grand_total = data.get('grand_total', grand_total_unrounded)
    pdf.set_font(pdf.default_font, "B", 10)
    pdf.cell(summary_width, 7, "Final Amount to be Paid", border=1, align="R")
    pdf.cell(last_col_width, 7, f"{grand_total:,.2f}", border=1, align="R")
    pdf.ln(5)

    # --- Enhanced Box for Terms & Conditions and Bank Details ---
    # Terms & Conditions with first 6 terms in bold
    price_validity = data.get('price_validity', '10 days from Quotation date')
    terms = [
        ("1. Above charges are Inclusive of GST.", ""),
        ("2. Any changes in Govt. duties, Taxes & Forex rate at the time of dispatch shall be applicable.", ""),
        ("3. TDS should not be deducted at the time of payment as per Govt. NOTIFICATION NO. 21/2012 [F.No.142/10/2012-SO (TPL)] S.O. 1323(E), DATED 13-6-2012.", ""),
        ("4. ELD licenses are paper licenses that do not contain media.", ""),
        ("5. An Internet connection is required to access cloud services.", ""),
        ("6. Training will be charged at extra cost depending on no. of participants.", ""),
        ("7. Price Validity: ", price_validity),
        ("8. Payment: ", "100% Advance along with purchase order"),
        ("9. Delivery period: ", "1-2 Weeks from the date of Purchase Order"),
        ("10. Support: ","Includes 12 months of technical support and software updates from OEM."),
        ("11. Installation: ","Online"),
        ("12. Cheque to be issued on name of: ", '"CM INFOTECH"'),
        ("13. Order to be placed on: ", "CM INFOTECH \nE/402, Ganesh Glory 11, Near BSNL Office, Jagatpur - Chenpur Road, Jagatpur Village,\nAhmedabad - 382481")
    ]

    # Bank Details
    bank_info = [
        ("Name", "CM INFOTECH"),
        ("Account Number", "88130420182"),
        ("IFSC Code", "IDFB0040335"),
        ("SWIFT Code", "IDFBINBBMUM"),
        ("Bank Name", "IDFC FIRST BANK"),
        ("Branch", "AHMEDABAD - SHYAMAL BRANCH"),
        ("MSME", "UDYAM-GJ-01-0117646"),
        ("GSTIN", "24ANMPP4891R1ZX"),
        ("PAN No", "ANMPP4891R")
    ]

    # Box dimensions aligned with the commercials table
    box_width = sum(col_widths)
    col1_width = box_width * 0.62  # 62% for Terms
    col2_width = box_width * 0.38  # 38% for Bank Details
    padding = 2
    line_height = 3.8
    header_height_box = 5.5

    # Measure Terms column height using exact drawing fonts/widths
    terms_content_height = 0
    for i, (label, value) in enumerate(terms):
        if i < 6:
            pdf.set_font(pdf.default_font, "B", 10)
            lines = pdf.multi_cell(col1_width - 2*padding, line_height, label, split_only=True)
        elif value:
            pdf.set_font(pdf.default_font, "", 10)
            label_w = pdf.get_string_width(label)
            pdf.set_font(pdf.default_font, "B", 10)
            remaining_width = col1_width - 2*padding - label_w
            lines = pdf.multi_cell(remaining_width, line_height, value, split_only=True)
        else:
            pdf.set_font(pdf.default_font, "", 10)
            lines = pdf.multi_cell(col1_width - 2*padding, line_height, label, split_only=True)
        terms_content_height += max(len(lines), 1) * line_height

    # Measure Bank Details column height using exact drawing fonts/widths
    bank_items_height = 0
    for label, value in bank_info:
        pdf.set_font(pdf.default_font, "", 10)
        label_text = f"{label}: "
        label_w = pdf.get_string_width(label_text)
        pdf.set_font(pdf.default_font, "B", 10)
        remaining_width = col2_width - 2*padding - label_w
        lines = pdf.multi_cell(remaining_width, line_height, value, split_only=True)
        bank_items_height += max(len(lines), 1) * line_height

    # Exact signature height: Yours Truly (5) + For CM INFOTECH (5) + stamp area (22 or 8) + 4 lines x 4 (16)
    has_stamp = bool(data.get('stamp_path') and os.path.exists(data['stamp_path']))
    signature_height = 5 + 5 + (22 if has_stamp else 8) + 16
    bank_signature_gap = 3.5

    terms_height = padding + header_height_box + terms_content_height + padding
    bank_total_height = padding + header_height_box + bank_items_height + bank_signature_gap + signature_height + padding
    box_height = max(terms_height, bank_total_height)

    # Start the box on a new page if it won't fit cleanly above the footer
    if pdf.get_y() + box_height > max_content_y:
        pdf.add_page()
        pdf.set_y(30)

    x_start = pdf.l_margin
    y_start = pdf.get_y()

    # Disable auto page break while drawing the pre-measured box so no line spills onto a blank page
    prev_auto_pb = pdf.auto_page_break
    prev_b_margin = pdf.b_margin
    pdf.set_auto_page_break(False)
    try:
        # Draw the main box
        pdf.rect(x_start, y_start, box_width, box_height)

        # Draw vertical separator line
        pdf.line(x_start + col1_width, y_start, x_start + col1_width, y_start + box_height)

        # Terms & Conditions header
        pdf.set_font(pdf.default_font, "B", 12)
        pdf.set_text_color(0, 0, 0)
        pdf.set_xy(x_start + padding, y_start + padding)
        pdf.cell(col1_width - 2*padding, 5, "Terms & Conditions:", ln=True)

        # Terms content - INSIDE THE BOX
        terms_y = y_start + padding + header_height_box
        for i, (label, value) in enumerate(terms):
            pdf.set_xy(x_start + padding, terms_y)
            
            if i < 6:  # First 6 terms - ALL BOLD
                pdf.set_font(pdf.default_font, "B", 10)
                pdf.multi_cell(col1_width - 2*padding, line_height, label)
                
            elif value:  # Terms 7-13 with mixed formatting (label + bold value)
                # Write the regular font part
                pdf.set_font(pdf.default_font, "", 10)
                label_w = pdf.get_string_width(label)
                pdf.cell(label_w, line_height, label, ln=0)
                
                # Write the bold part
                pdf.set_font(pdf.default_font, "B", 10)
                remaining_width = col1_width - 2*padding - label_w
                pdf.multi_cell(remaining_width, line_height, value)
                
                # Reset to regular font
                pdf.set_font(pdf.default_font, "", 10)
            else:
                # Regular terms without special formatting
                pdf.set_font(pdf.default_font, "", 10)
                pdf.multi_cell(col1_width - 2*padding, line_height, label)
            
            terms_y = pdf.get_y()

        # Bank Details header - INSIDE THE BOX
        pdf.set_font(pdf.default_font, "B", 12)
        pdf.set_text_color(0, 0, 0)
        pdf.set_xy(x_start + col1_width + padding, y_start + padding)
        pdf.cell(col2_width - 2*padding, 5, "Bank Details:", ln=True)

        # Bank details content - INSIDE THE BOX
        bank_y = y_start + padding + header_height_box
        for label, value in bank_info:
            pdf.set_xy(x_start + col1_width + padding, bank_y)
            
            # Write label in regular font
            pdf.set_font(pdf.default_font, "", 10)
            label_text = f"{label}: "
            label_w = pdf.get_string_width(label_text)
            pdf.cell(label_w, line_height, label_text, ln=0)
            
            # Write value in BOLD font
            pdf.set_font(pdf.default_font, "B", 10)
            remaining_width = col2_width - 2*padding - label_w
            pdf.multi_cell(remaining_width, line_height, value)
            
            bank_y = pdf.get_y()

        # --- Signature Block INSIDE BANK DETAILS BOX (drawn ONCE, after all bank details) ---
        signature_start_y = y_start + box_height - padding - signature_height

        pdf.set_font(pdf.default_font, "B", 10)
        pdf.set_text_color(0, 0, 0)
        pdf.set_xy(x_start + col1_width + padding, signature_start_y)
        pdf.cell(col2_width - 2*padding, 5, "Yours Truly,", ln=True)

        pdf.set_xy(x_start + col1_width + padding, pdf.get_y())
        pdf.cell(col2_width - 2*padding, 5, "For CM INFOTECH", ln=True)

        # --- Signature Block with Dynamic Sales Person ---
        sales_person_code = data.get('sales_person_code', 'DP')
        sales_person_info = SALES_PERSON_MAPPING.get(sales_person_code, SALES_PERSON_MAPPING['DP'])

        # Add stamp between "For CM INFOTECH" and sales person name
        if has_stamp:
            try:
                # Position stamp below "For CM INFOTECH"
                stamp_y = pdf.get_y() + 2  # Small space after "For CM INFOTECH"
                stamp_x = x_start + col1_width + padding
                pdf.image(data['stamp_path'], x=stamp_x, y=stamp_y, w=20)
                # Move cursor down after stamp
                pdf.set_y(stamp_y + 20)
            except:
                pdf.set_y(pdf.get_y() + 8)  # If stamp fails, add some space
        else:
            pdf.set_y(pdf.get_y() + 8)  # Space if no stamp

        # Sales person name
        pdf.set_font(pdf.default_font, "", 9)
        pdf.set_xy(x_start + col1_width + padding, pdf.get_y())
        pdf.cell(col2_width - 2*padding, 4, sales_person_info["name"], ln=True)

        # DYNAMIC DESIGNATION - Shows different designation based on sales person selected
        pdf.set_xy(x_start + col1_width + padding, pdf.get_y())
        pdf.cell(col2_width - 2*padding, 4, sales_person_info["designation"], ln=True)

        # Clickable email in signature
        pdf.set_font(pdf.default_font, "", 9)
        pdf.set_text_color(0, 0, 0)
        pdf.set_xy(x_start + col1_width + padding, pdf.get_y())
        label = "Email: "
        label_w = pdf.get_string_width(label)
        pdf.cell(label_w, 4, label, ln=0)
        pdf.set_font(pdf.default_font, "U", 9)
        pdf.set_text_color(0, 0, 255)
        pdf.cell(col2_width - 2*padding - label_w, 4, sales_person_info["email"],
                 ln=True, link=f"mailto:{sales_person_info['email']}")

        # Clickable phone in signature
        pdf.set_text_color(0, 0, 0)
        pdf.set_font(pdf.default_font, "", 9)
        pdf.set_xy(x_start + col1_width + padding, pdf.get_y())
        label = "Mobile: "
        label_w = pdf.get_string_width(label)
        pdf.cell(label_w, 4, label, ln=0)
        pdf.set_font(pdf.default_font, "U", 9)
        pdf.set_text_color(0, 0, 255)
        pdf.cell(col2_width - 2*padding - label_w, 4, sales_person_info["mobile"],
                 ln=True, link=f"tel:{sales_person_info['mobile'].replace(' ', '').replace('+', '')}")
        pdf.set_text_color(0, 0, 0)
    finally:
        pdf.set_auto_page_break(prev_auto_pb, margin=prev_b_margin)

    # Move cursor below the box
    pdf.set_xy(x_start, y_start + box_height + 10)

    
def create_quotation_pdf(quotation_data, logo_path=None, stamp_path=None):
    """Orchestrates the creation of the two-page PDF."""
    sales_person_code = quotation_data.get('sales_person_code', 'DP')
    pdf = QUOTATION_PDF(quotation_number=quotation_data['quotation_number'], 
                        quotation_date=quotation_data['quotation_date'],
                        sales_person_code=sales_person_code)
    
    # Set logo path for header
    if logo_path and os.path.exists(logo_path):
        pdf.logo_path = logo_path
    
    quotation_data['stamp_path'] = stamp_path

    pdf.add_page()
    
    # 1. Add Page 1 (Introduction Letter)
    add_page_one_intro(pdf, quotation_data)

    # 2. Add Page 2 (Commercials, Terms, Bank Details)
    add_page_two_commercials(pdf, quotation_data)
    
    # Handle PDF output properly
    try:
        pdf_output = pdf.output(dest='S')
        
        if isinstance(pdf_output, str):
            return pdf_output.encode('latin-1')
        elif isinstance(pdf_output, bytearray):
            return bytes(pdf_output)
        elif isinstance(pdf_output, bytes):
            return pdf_output
        else:
            return str(pdf_output).encode('latin-1')
            
    except Exception:
        # Fallback method
        try:
            buffer = io.BytesIO()
            pdf.output(dest=buffer)
            return buffer.getvalue()
        except Exception as e:
            st.error(f"PDF generation failed: {e}")
            return b""

from fpdf import FPDF
# --- PDF Class for Tax Invoice ---
class PDF(FPDF):
    def __init__(self):
        super().__init__()
        
        font_dir = os.path.join(os.path.dirname(__file__), "fonts")
        try:
            self.add_font("Calibri", "", os.path.join(font_dir, "calibri.ttf"), uni=True)
            self.add_font("Calibri", "B", os.path.join(font_dir, "calibrib.ttf"), uni=True)
            self.add_font("Calibri", "I", os.path.join(font_dir, "calibrii.ttf"), uni=True)
            self.add_font("Calibri", "BI", os.path.join(font_dir, "calibriz.ttf"), uni=True)
            self.default_font = "Calibri"
        except:
            self.default_font = "Helvetica"

        self.set_font(self.default_font, "", 8)
        self.set_left_margin(10)
        self.set_right_margin(15)
        
        # Store logo file path for use in header
        self.logo_file = None

    def header(self):
        # Add logo on every page (including second page)
        if self.logo_file and self.page_no() >= 1:  # Show logo on all pages
            try:
                self.image(self.logo_file, x=155, y=8, w=50)
            except Exception as e:
                # You can add a warning here if needed, but don't show in header
                pass
        self.ln(9)
        self.set_font(self.default_font, "B", 15)
        self.cell(0, 6, "TAX INVOICE", ln=True, align="C")
        self.ln(1)
        
    def footer(self):
        # Position at 1.5 cm from bottom
        self.set_y(-15)
        
        # Footer content
        # self.set_font(self.default_font, "I", 10)
        # self.cell(0, 4, "SUBJECT TO AHMEDABAD JURISDICTION", ln=True, align="C")

        self.set_font(self.default_font, "I", 10)
        self.cell(0, 4, "This is a Computer Generated Invoice", ln=True, align="C")
        
        self.set_font(self.default_font, "", 10)
        self.cell(0, 4, "E/402, Ganesh Glory 11, Near BSNL Office, Jagatpur - Chenpur Road, Jagatpur Village, Ahmedabad - 382481", ln=True, align="C")
        
        # Clickable contact info
        self.set_font(self.default_font, "U", 10)
        self.set_text_color(0, 0, 255)
        
        email1 = "info@cminfotech.com"
        phone_number = "+91 873 391 5721"
        website = "www.cminfotech.com"
        
        # Center the contact information
        contact_text = f"{email1} | {phone_number} | {website}"
        contact_width = self.get_string_width(contact_text)
        x_contact = (self.w - contact_width) / 2
        
        self.set_x(x_contact)
        self.cell(self.get_string_width(email1), 4, email1, link=f"mailto:{email1}")
        self.set_x(x_contact + self.get_string_width(email1) + self.get_string_width(" | "))
        self.cell(self.get_string_width(phone_number), 4, phone_number, link=f"tel:{phone_number}")
        self.set_x(x_contact + self.get_string_width(email1) + self.get_string_width(" | ") + self.get_string_width(phone_number) + self.get_string_width(" | "))
        self.cell(self.get_string_width(website), 4, website, link="https://www.cminfotech.com/")
        
        self.set_text_color(0, 0, 0)


# --- Function to Create Invoice PDF ---
def create_invoice_pdf(invoice_data, logo_file="logo_final.jpg", stamp_file="stamp.jpg"):
    pdf = PDF()
    pdf.set_auto_page_break(auto=True, margin=10)
    
    # Store logo file path in the PDF instance for use in header
    pdf.logo_file = logo_file
    
    pdf.add_page()

    # --- Logo on top right --- (This will now be handled by header() on all pages)
    # Remove the individual logo placement since it's now in header()

    # === HEADER (Vendor + Invoice Details) ===
    pdf.set_font(pdf.default_font, "B", 13)
    pdf.cell(95, 8, "CM INFOTECH.", border="LRT", ln=0)
    pdf.cell(48, 8, "Invoice No.", border=1, ln=0, align="L")
    pdf.cell(48, 8, "Invoice Date", border=1, ln=1, align="L")

    y_left_start = pdf.get_y()

    # --- Left Side (Vendor Details) ---
    pdf.set_font(pdf.default_font, "", 12)
    pdf.multi_cell(95, 4, invoice_data['vendor']['address'], border="L")
    
    # Vendor details lines
    vendor_lines = [
        ("GST No. : ", invoice_data['vendor']['gst']),
        ("MSME Registration No. : ", invoice_data['vendor']['msme']),
        ("E-Mail : ", "cm.infotech2014@gmail.com"),
        ("Mobile No. : ", "8733915721"),
    ]
    
    for i, (label, value) in enumerate(vendor_lines):
        pdf.set_x(10)
        pdf.set_font(pdf.default_font, "B", 12)
        label_width = pdf.get_string_width(label) 
        pdf.cell(label_width, 6, label, border="L", ln=0)
        pdf.set_font(pdf.default_font, "", 12)
        border = "R" if i < len(vendor_lines) - 1 else "R"
        pdf.cell(95 - label_width, 6, value, border=border, ln=1)

    y_left_end = pdf.get_y()

    # --- Right Side (Invoice Details) ---
    pdf.set_xy(105, y_left_start)
    pdf.set_font(pdf.default_font, "", 12)
    pdf.cell(48, 8, invoice_data['invoice']['invoice_no'], border="LR", ln=0, align="L")
    pdf.cell(48, 8, invoice_data['invoice']['date'], border="R", ln=1, align="L")

    # Payment terms - NOW AS INPUT
    pdf.set_x(105)
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.cell(48, 8, "Mode/Terms of Payment:", border="LRT", ln=0)
    pdf.set_font(pdf.default_font, "", 12)

    # Use multi_cell to wrap text to next line - NOW USING INPUT VALUE
    payment_terms = invoice_data['invoice_details'].get('payment_terms', '100% Advance with Purchase')

    # Get current Y position before adding the cell
    y_before = pdf.get_y()

    # Set position and draw the payment terms cell
    pdf.set_xy(153, y_before)
    pdf.multi_cell(48, 4, payment_terms, border="LRT", align="L")

    # Get Y position after adding the cell
    y_after = pdf.get_y()

    # Calculate the actual height of the content
    actual_height = y_after - y_before

    # If the actual height is less than 8mm, add an empty cell to make up the difference
    if actual_height < 8:
        remaining_height = 8 - actual_height
        pdf.set_xy(153, y_after)
        pdf.cell(48, remaining_height, "", border="LR", ln=True)

    # Supplier's reference
    pdf.set_x(105)
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.cell(48, 8, "Supplier's Reference:", border="LRT", ln=0)
    pdf.set_font(pdf.default_font, "", 12)
    other_ref_value = invoice_data['Reference']['Suppliers_Reference']
    pdf.cell(48, 8, other_ref_value, border="LRTB", ln=1)

    # Other's reference
    pdf.set_x(105)
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.cell(48, 8, "Other's Reference:", border="LRTB", ln=0)
    pdf.set_font(pdf.default_font, "", 12)
    other_ref_value = invoice_data['Reference']['Other']
    pdf.cell(48, 8, other_ref_value, border="LRTB", ln=1)

    # === BUYER SECTION ===
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.cell(95, 6, "Buyer", border="LT", ln=0)
    pdf.cell(48, 6, "Buyer's Order No.", border=1, ln=0, align="L")
    pdf.cell(48, 6, "Buyer's Order Date", border=1, ln=1, align="L")

    y_buyer_start = pdf.get_y()

    # --- Buyer Left Details ---
    y_left_buyer_start = pdf.get_y()
    
    # Buyer name and address
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.multi_cell(95, 5, invoice_data['buyer']['name'], border="LR")
    
    pdf.set_font(pdf.default_font, "", 12)
    pdf.multi_cell(95, 4, invoice_data['buyer']['address'], border="LR")
    
    # Buyer contact details
    buyer_lines = [
        ("Email :",invoice_data['buyer']['email']),
        ("Mobile No :",invoice_data['buyer']['mobile']),
        ("GST No. :",invoice_data['buyer']['gst']),
    ]
    
    for i, (label, value) in enumerate(buyer_lines):
        pdf.set_x(10)
        pdf.set_font(pdf.default_font, "B", 12)
        label_width = pdf.get_string_width(label) + 1
        pdf.cell(label_width, 6, label, border="L", ln=0)
        pdf.set_font(pdf.default_font, "", 12)
        border = "R" if i < len(buyer_lines) - 1 else "R"
        pdf.cell(95 - label_width, 6, value, border=border, ln=1)

    y_buyer_left_end = pdf.get_y()
    total_left_height = y_buyer_left_end - y_left_buyer_start

    # --- Buyer Right Details ---
    pdf.set_xy(105, y_buyer_start)
    
    # Calculate right side cell heights to match left side
    num_right_rows = 4
    right_cell_height = total_left_height / num_right_rows
    
    # Row 1: Buyer's Order No/Date
    pdf.set_font(pdf.default_font, "", 12)
    pdf.cell(48, right_cell_height, invoice_data['invoice_details']['buyers_order_no'], border="LR", ln=0, align="L")
    pdf.cell(48, right_cell_height, invoice_data['invoice_details']['buyers_order_date'], border="R", ln=1, align="L")

    # Row 2: Dispatched Through
    pdf.set_x(105)
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.cell(48, right_cell_height, "Dispatched Through", border="LRT", ln=0)
    pdf.set_font(pdf.default_font, "", 12)
    pdf.cell(48, right_cell_height, invoice_data['invoice_details']['dispatched_through'], border="RT", ln=1)

    # Row 3: Destination
    pdf.set_x(105)
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.cell(48, right_cell_height, "Destination", border="LRT", ln=0)
    pdf.set_font(pdf.default_font, "", 12)
    destination = invoice_data['invoice_details'].get('destination', 'Vadodara')
    pdf.cell(48, right_cell_height, destination, border="RT", ln=1)

    # Row 4: Terms of delivery
    pdf.set_x(105)
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.cell(48, right_cell_height, "Terms of delivery", border="LRT", ln=0)
    pdf.set_font(pdf.default_font, "", 12)
    pdf.cell(48, right_cell_height, invoice_data['invoice_details']['terms_of_delivery'], border="LRT", ln=1)

    # Set Y position to continue from the maximum height
    pdf.set_y(max(y_buyer_left_end, y_buyer_start + total_left_height))
    
    pdf.ln(0.3)
    
    # --- Item Table Header ---
    pdf.set_font(pdf.default_font, "B", 12)
    col_widths = [13, 82, 22, 23, 23, 28]
    
    # Header row
    pdf.cell(col_widths[0], 5, "Sr.No.", border=1, align="C")
    pdf.cell(col_widths[1], 5, "Description of Goods", border=1, align="C")
    pdf.cell(col_widths[2], 5, "HSN/SAC", border=1, align="C")
    pdf.cell(col_widths[3], 5, "Quantity", border=1, align="C")
    pdf.cell(col_widths[4], 5, "Unit Rate", border=1, align="C")
    pdf.cell(col_widths[5], 5, "Amount", border=1, ln=True, align="C")

    # --- Items ---
    pdf.set_font(pdf.default_font, "", 12)
    line_height = 5

    # Store HSN/SAC codes for use in tax summary
    hsn_codes = []
    
    for i, item in enumerate(invoice_data["items"], start=1):
        # Store HSN code for tax summary
        hsn_codes.append(item['hsn'])
        
        # Check if we need a new page before adding each item
        if pdf.get_y() + 25 > pdf.page_break_trigger:
            pdf.add_page()
            # Re-add header for new page
            pdf.set_font(pdf.default_font, "B", 12)
            pdf.cell(col_widths[0], 5, "Sr. No.", border=1, align="C")
            pdf.cell(col_widths[1], 5, "Description of Goods", border=1, align="C")
            pdf.cell(col_widths[2], 5, "HSN/SAC", border=1, align="C")
            pdf.cell(col_widths[3], 5, "Quantity", border=1, align="C")
            pdf.cell(col_widths[4], 5, "Unit Rate", border=1, align="C")
            pdf.cell(col_widths[5], 5, "Amount", border=1, ln=True, align="C")
            pdf.set_font(pdf.default_font, "", 12)
            
        x_start = pdf.get_x()
        y_start = pdf.get_y()

        # Description cell (multi-line)
        pdf.set_xy(x_start + col_widths[0], y_start)
        pdf.multi_cell(col_widths[1], line_height, item['description'], border="LRT", align="L")
        y_after_desc = pdf.get_y()
        
        row_height = y_after_desc - y_start
        
        # Other cells for the row WITH COMMA FORMATTING
        pdf.set_xy(x_start, y_start)
        pdf.multi_cell(col_widths[0], row_height, str(i), border="LRT", align="C")
        
        pdf.set_xy(x_start + col_widths[0] + col_widths[1], y_start)
        pdf.multi_cell(col_widths[2], row_height, item['hsn'], border="LRT", align="C")
        
        pdf.set_xy(x_start + sum(col_widths[:3]), y_start)
        pdf.multi_cell(col_widths[3], row_height, str(item['quantity']), border="LRT", align="C")
        
        pdf.set_xy(x_start + sum(col_widths[:4]), y_start)
        pdf.multi_cell(col_widths[4], row_height, f"{item['unit_rate']:,.2f}", border="LRT", align="R")  # Added comma formatting
        
        amount = item['quantity'] * item['unit_rate']
        pdf.set_xy(x_start + sum(col_widths[:-1]), y_start)
        pdf.multi_cell(col_widths[5], row_height, f"{amount:,.2f}", border="LRT", align="R")  # Added comma formatting

        pdf.set_xy(x_start, y_start + row_height)

    # --- ADD EMPTY PRODUCT TABLE ROW FOR SPACE ---
    x_start = pdf.get_x()
    y_start = pdf.get_y()
    
    # Create an empty row with the same structure
    empty_row_height = 15  # Height for the empty space row
    
    pdf.set_xy(x_start, y_start)
    pdf.multi_cell(col_widths[0], empty_row_height, "", border="LRB", align="C")
    
    pdf.set_xy(x_start + col_widths[0], y_start)
    pdf.multi_cell(col_widths[1], empty_row_height, "", border="LRB", align="C")
    
    pdf.set_xy(x_start + col_widths[0] + col_widths[1], y_start)
    pdf.multi_cell(col_widths[2], empty_row_height, "", border="LRB", align="C")
    
    pdf.set_xy(x_start + sum(col_widths[:3]), y_start)
    pdf.multi_cell(col_widths[3], empty_row_height, "", border="LRB", align="C")
    
    pdf.set_xy(x_start + sum(col_widths[:4]), y_start)
    pdf.multi_cell(col_widths[4], empty_row_height, "", border="LRB", align="C")
    
    pdf.set_xy(x_start + sum(col_widths[:-1]), y_start)
    pdf.multi_cell(col_widths[5], empty_row_height, "", border="LRB", align="C")
    
    pdf.set_xy(x_start, y_start + empty_row_height)

    # Check if we need a new page before totals
    if pdf.get_y() + 60 > pdf.page_break_trigger:
        pdf.add_page()

# --- Totals WITH COMMA FORMATTING ---
    pdf.set_font(pdf.default_font, "B", 12)
    total_width = sum(col_widths[:5])
    pdf.ln(0.2)
    pdf.cell(total_width, 5, "Basic Amount", border=1, align="L")
    pdf.cell(col_widths[5], 5, f"{invoice_data['totals']['basic_amount']:,.2f}", border=1, ln=True, align="R")  # Added comma formatting
    
    pdf.cell(total_width, 5, "SGST @ 9%", border=1, align="L")
    pdf.cell(col_widths[5], 5, f"{invoice_data['totals']['sgst']:,.2f}", border=1, ln=True, align="R")  # Added comma formatting
    
    pdf.cell(total_width, 5, "CGST @ 9%", border=1, align="L")
    pdf.cell(col_widths[5], 5, f"{invoice_data['totals']['cgst']:,.2f}", border=1, ln=True, align="R")  # Added comma formatting
    
    # Add Round Off row if needed WITH COMMA FORMATTING
    round_off = invoice_data['totals']['final_amount'] - (invoice_data['totals']['basic_amount'] + invoice_data['totals']['sgst'] + invoice_data['totals']['cgst'])
    if round_off != 0:
        pdf.cell(total_width, 5, "Round Off", border=1, align="L")
        pdf.cell(col_widths[5], 5, f"{round_off:,.2f}", border=1, ln=True, align="R")  # Added comma formatting

    pdf.cell(total_width, 5, "Final Amount to be Paid", border=1, align="L")
    pdf.cell(col_widths[5], 5, f"{invoice_data['totals']['final_amount']:,.2f}", border=1, ln=True, align="R")  # Added comma formatting

    
    # --- Amount in Words ---
    # First set the position and draw the border
    pdf.cell(191, 5, "", border=1, ln=True)

    # Now go back and write the text with mixed formatting
    pdf.set_y(pdf.get_y() - 5)  # Move back up to the same line
    pdf.set_x(10)  # Starting X position

    # Get the text
    label = "Amount Chargeable (in words): "
    amount_text = invoice_data['totals']['amount_in_words']
    total_text = label + amount_text

    # Calculate available width
    available_width = 191 - 4  # Total width minus margins

    # Try different font sizes to fit on one line
    fits_on_one_line = False
    for font_size in [12, 11, 10, 9, 8]:
        pdf.set_font(pdf.default_font, "B", font_size)
        label_width = pdf.get_string_width(label)
        
        pdf.set_font(pdf.default_font, "", font_size)
        amount_width = pdf.get_string_width(amount_text)
        
        total_width = label_width + amount_width
        
        if total_width <= available_width:
            # This font size works
            fits_on_one_line = True
            
            # Write label in bold
            pdf.set_font(pdf.default_font, "B", font_size)
            pdf.cell(label_width, 5, label, ln=0)
            
            # Write amount in normal font
            pdf.set_font(pdf.default_font, "", font_size)
            pdf.cell(amount_width, 5, amount_text, ln=True)
            break

    # If even size 8 doesn't fit, we need a different approach
    if not fits_on_one_line:
        # Use size 8 and let it wrap, but keep as much as possible on same line
        pdf.set_font(pdf.default_font, "B", 8)
        label_width = pdf.get_string_width(label)
        pdf.cell(label_width, 5, label, ln=0)
        
        pdf.set_font(pdf.default_font, "", 8)
        
        # Find how much of the amount can fit on the same line
        words = amount_text.split()
        first_line = ""
        remaining_words = []
        remaining_width = available_width - label_width
        
        for word in words:
            test_line = first_line + " " + word if first_line else word
            if pdf.get_string_width(test_line) <= remaining_width:
                first_line = test_line
            else:
                remaining_words = words[words.index(word):]
                break
        
        # Write first part on same line
        pdf.cell(pdf.get_string_width(first_line), 5, first_line, ln=True)
        
        # Write remaining on next line
        if remaining_words:
            pdf.set_x(10)
            pdf.multi_cell(191, 4, " ".join(remaining_words), align='L')

    # Check if we need a new page before tax summary
    if pdf.get_y() + 60 > pdf.page_break_trigger:
        pdf.add_page()

    # --- Tax Summary Table ---
    pdf.set_font(pdf.default_font, "B", 12)
    
    # Main header
    pdf.cell(34, 10, "HSN/SAC", border="LRT", align="C")
    pdf.cell(34, 10, "Taxable Value", border="LRT", align="C")
    pdf.cell(60, 5, "Central Tax", border=1, align="C")
    pdf.cell(63, 5, "State Tax", border=1, ln=True, align="C")

    # Sub-header
    pdf.cell(34, 1, "", border="L", ln=False)
    pdf.cell(34, 1, "", border="L", ln=False)
    pdf.cell(30, 5, "Rate", border="L", align="C")
    pdf.cell(30, 5, "Amount", border="LR", align="C")
    pdf.cell(32, 5, "Rate", border="L", align="C")
    pdf.cell(31, 5, "Amount", border="LR", ln=True, align="C")

    pdf.set_font(pdf.default_font, "", 12)
    
    # Get the HSN code from the first item (assuming all items have same HSN)
    # If you have multiple HSN codes, you might want to aggregate them differently
    primary_hsn = hsn_codes[0] if hsn_codes else ""
    
    hsn_tax_value = sum(item['quantity'] * item['unit_rate'] for item in invoice_data["items"])
    hsn_sgst = hsn_tax_value * 0.09
    hsn_cgst = hsn_tax_value * 0.09
    
    # Data row - using the actual HSN code from products WITH COMMA FORMATTING
    pdf.cell(34, 5, primary_hsn, border=1, align="C")
    pdf.cell(34, 5, f"{hsn_tax_value:,.2f}", border=1, align="C")  # Added comma formatting
    pdf.cell(30, 5, "9%", border=1, align="C")
    pdf.cell(30, 5, f"{hsn_sgst:,.2f}", border=1, align="C")  # Added comma formatting
    pdf.cell(32, 5, "9%", border=1, align="C")
    pdf.cell(31, 5, f"{hsn_cgst:,.2f}", border=1, ln=True, align="C")  # Added comma formatting

    # Total row WITH COMMA FORMATTING
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.cell(34, 5, "Total", border=1, align="C")
    pdf.cell(34, 5, f"{hsn_tax_value:,.2f}", border=1, align="C")  # Added comma formatting
    pdf.cell(30, 5, "", border=1, align="C")
    pdf.cell(30, 5, f"{hsn_sgst:,.2f}", border=1, align="C")  # Added comma formatting
    pdf.cell(32, 5, "", border=1, align="C")
    pdf.cell(31, 5, f"{hsn_cgst:,.2f}", border=1, ln=True, align="C")  # Added comma formatting
    
    # --- Tax Amount in Words ---
    # Save current position
    current_y = pdf.get_y()
    current_x = pdf.get_x()

    label_part = "Tax Amount (in words): "
    value_part = invoice_data['totals']['tax_in_words']

    # Calculate available width
    available_width = 195 - 4  # Total width minus margins

    # Try different font sizes to fit on one line
    fits_on_one_line = False
    for font_size in [12, 11, 10, 9, 8]:
        pdf.set_font(pdf.default_font, "B", font_size)
        label_width = pdf.get_string_width(label_part)
        
        pdf.set_font(pdf.default_font, "", font_size)
        value_width = pdf.get_string_width(value_part)
        
        total_width = label_width + value_width
        
        if total_width <= available_width:
            # This font size works
            fits_on_one_line = True
            
            # Write label in bold
            pdf.set_font(pdf.default_font, "B", font_size)
            pdf.cell(label_width, 5, label_part, border="LTB", ln=0)
            
            # Write value in normal font on same line
            pdf.set_font(pdf.default_font, "", font_size)
            remaining_width = available_width - label_width
            pdf.cell(remaining_width, 5, value_part, border="TRB", ln=True)
            break

    # If even size 8 doesn't fit
    if not fits_on_one_line:
        # Use size 8 and keep as much as possible on same line
        pdf.set_font(pdf.default_font, "B", 8)
        label_width = pdf.get_string_width(label_part)
        pdf.cell(label_width, 5, label_part, border="LTB", ln=0)
        
        pdf.set_font(pdf.default_font, "", 8)
        
        # Find how much of the value can fit on the same line
        words = value_part.split()
        first_line = ""
        remaining_words = []
        remaining_width = available_width - label_width
        
        for word in words:
            test_line = first_line + " " + word if first_line else word
            if pdf.get_string_width(test_line) <= remaining_width:
                first_line = test_line
            else:
                remaining_words = words[words.index(word):]
                break
        
        # Write first part on same line
        pdf.cell(pdf.get_string_width(first_line), 5, first_line, border="TRB", ln=True)
        
        # Write remaining on next line with proper borders
        if remaining_words:
            pdf.set_x(current_x)
            pdf.multi_cell(189.7, 4, " ".join(remaining_words), border="LRB", align='L')

    # pdf.set_font(pdf.default_font, "B", 12)
    # # Write just the label part in bold
    # label_part = "Declaration: IT IS HEREBY DECLARED THAT THE SOFTWARE HAS ALREADY BEEN DEDUCTED FOR TDS/WITH HOLDING TAX AND BY VIRTUE OF NOTIFICATION NO.: 21/20, SO 1323[E] DT 13/06/2012, YOU ARE EXEMPTED FROM DEDUCTING TDS ON PAYMENT/CREDIT AGAINST THIS INVOICE "
    # pdf.cell(pdf.get_string_width(label_part), 5, label_part, border="LTB", ln=0)
    

    # Check if we need a new page before footer content
    if pdf.get_y() + 80 > pdf.page_break_trigger:
        pdf.add_page()

    # --- Bank Details & Declaration (Side by Side) ---
    pdf.set_font(pdf.default_font, "B", 10)
    # Declaration on LEFT, Bank Details on RIGHT
    pdf.cell(95, 5, "Declaration:", ln=0, border=1)  # Left column
    pdf.cell(96, 5, "Company's Bank Details", ln=1, border=1)  # Right column

    # Save current Y position
    y_before = pdf.get_y()
    x_left = pdf.get_x()

    # --- Left column (Declaration) ---
    pdf.set_xy(x_left, y_before)
    pdf.set_font(pdf.default_font, "", 10)
    pdf.multi_cell(95, 4, invoice_data['declaration'], border=1)
    y_after_left = pdf.get_y()

    # --- Right column (Bank Details) ---
    # Reset X position for right column
    pdf.set_xy(x_left + 95, y_before)

    # Bank details lines
    bank_lines = [
        ("Bank Name", "IDFC FIRST BANK"),
        ("Branch", "AHMEDABAD Shyamal Branch"),
        ("Account No", "88130420182"),
        ("IFS Code", "IDFB0040335")
    ]

    pdf.set_font(pdf.default_font, "", 10)

    # Fixed positions for perfect alignment in right column
    label_start_x = x_left + 95  # Start of right column
    colon_x = label_start_x + 25  # Fixed position for all colons
    value_start_x = colon_x + 5   # Fixed position for values (after colon + space)

    # Draw bank details with perfectly aligned colons
    current_y = y_before
    for label, value in bank_lines:
        # Set position for label
        pdf.set_xy(label_start_x, current_y)
        pdf.set_font(pdf.default_font, "B", 10)
        pdf.cell(25, 5, label, border="L", ln=0)  # Fixed width for labels, left border
        
        # Set position for colon (same X for all lines)
        pdf.set_xy(colon_x, current_y)
        pdf.cell(5, 5, ":", ln=0)  # Just the colon
        
        # Set position for value
        pdf.set_xy(value_start_x, current_y)
        pdf.set_font(pdf.default_font, "", 10)
        pdf.cell(66, 5, value, border="R", ln=1)  # Add right border to values
        
        current_y += 5

    y_after_right = current_y

    # Set Y to the maximum of both columns
    max_y = max(y_after_left, y_after_right)
    pdf.set_y(max_y)

    # --- Signature Boxes (Side by Side) ---
    y_signature_start = pdf.get_y()

    # Left side - Terms box
    pdf.set_font(pdf.default_font, "B", 10)
    pdf.cell(95, 6, "Terms:", border="LRTB", ln=0, align="L")

    # Right side - Our Company Signature box header
    pdf.cell(96, 6, "For CM INFOTECH.", border="LRT", ln=1, align="C")

    # Create the boxes with heights
    left_box_height = 33
    right_signature_box_height = 33

    # --- LEFT BOX - TERMS WITH PROPER WRAPPING ---
    # Draw border for left box
    pdf.set_xy(10, y_signature_start + 6)
    pdf.cell(95, left_box_height, "", border="LRB", ln=0)

    # Terms as separate lines with wrapping
    terms = [
        "1. PAYMENT TO BE A/C PAYEE 'CMINFOTECH'.",
        "2. ALL WARRANTY SUBJECT TO RESPECTIVE PRINCIPAL COMPANY'S POLICY.",
        "3. GOOD ONCE SOLD WILL NOT BE TAKEN BACK UNDER ANY CIRCUMSTANCES.",
        "4. INTEREST WILL BE CHARGED @24% PER ANNUM IF PAYMENT IS NOT MADE WITHIN TIME.",
    ]

    # Write terms in left box with wrapping
    text_x = 10  # Slight indent
    line_height = 3.5
    box_top_y = y_signature_start + 3
    max_width = 95  # Maximum width for text (95 - margins)

    # First, wrap each term to fit within the box
    wrapped_lines = []
    for term in terms:
        words = term.split()
        current_line = ""
        
        for word in words:
            test_line = current_line + " " + word if current_line else word
            if pdf.get_string_width(test_line) <= max_width:
                current_line = test_line
            else:
                if current_line:
                    wrapped_lines.append(current_line)
                current_line = word
        
        if current_line:
            wrapped_lines.append(current_line)

    # Calculate total height needed for all wrapped lines
    total_text_height = len(wrapped_lines) * line_height

    # Calculate starting Y to center text vertically
    text_start_y = box_top_y + (left_box_height - total_text_height) / 2

    # Draw each wrapped line
    current_y = text_start_y
    for line in wrapped_lines:
        pdf.set_xy(text_x, current_y)
        pdf.set_font(pdf.default_font, "", 9)
        pdf.cell(max_width, line_height, line, ln=1, align="L")
        current_y += line_height
    current_y += 1
    # Add signature line at the bottom
    signature_y = current_y
    pdf.set_xy(text_x, signature_y)
    pdf.set_font(pdf.default_font, "B", 9)
    label = "SIGNATURE:"
    label_width = pdf.get_string_width(label)
    pdf.cell(label_width, line_height, label, ln=0, align="L")

    # Draw signature line
    x1 = text_x + label_width + 2
    y1 = signature_y + 3
    x2 = x1 + (max_width - label_width - 4)
    pdf.line(x1, y1, x2, y1)

    current_y += line_height
    y_after_left_box = box_top_y + left_box_height

    # Right signature box (Our Company) - FIXED LAYOUT
    # Draw border first
    pdf.set_xy(105, y_signature_start + 6)
    pdf.cell(96, right_signature_box_height, "", border="LRB")

    # Add stamp if available (at the top)
    if stamp_file:
        try:
            stamp_width = 25
            stamp_x = 105 + (96 - stamp_width) / 2
            stamp_y = y_signature_start + 8  # Position near top
            pdf.image(stamp_file, x=stamp_x, y=stamp_y, w=stamp_width)
            
            # Adjust text position based on stamp
            text_start_y = stamp_y + stamp_width + 2
        except Exception as e:
            st.warning(f"Could not add stamp: {e}")
            text_start_y = y_signature_start + 12
    else:
        text_start_y = y_signature_start + 12

    # Company details - properly centered and spaced
    company_details = [
        "Authorized Signatory"
    ]

    pdf.set_font(pdf.default_font, "B", 10)
    pdf.set_text_color(0, 0, 0)

    # Calculate spacing
    total_details_height = len(company_details) * 5  # 5 units per line
    details_start_y = text_start_y - 1

    # Draw company details
    current_y = details_start_y
    for i, detail in enumerate(company_details):
        pdf.set_xy(105, current_y)
        
        # Use different font weights for different lines
        if i == 0: 
            pdf.set_font(pdf.default_font, "B", 11)
        
        pdf.cell(96, 5, detail, border=0, ln=0, align="C")
        current_y += 3

    # Optional: Add "MEDAS" if needed (smaller, at bottom)
    if "MEDAS" in invoice_data.get('company_details', ''):
        pdf.set_xy(105, current_y)
        pdf.set_font(pdf.default_font, "I", 8)
        pdf.cell(96, 4, "MEDAS", border=0, ln=0, align="C")

    # Set Y position to continue after both boxes
    pdf.set_y(max(y_after_left_box, y_signature_start + 6 + right_signature_box_height))

    # Add space before jurisdiction text
    pdf.ln(3)
    pdf.set_font(pdf.default_font, "I", 10)
    pdf.cell(0, 4, "SUBJECT TO AHMEDABAD JURISDICTION", ln=True, align="C")

    pdf_bytes = pdf.output(dest="S").encode('latin-1') if isinstance(pdf.output(dest="S"), str) else pdf.output(dest="S")
    return pdf_bytes
    # # --- Signature Boxes (Side by Side) ---
    # y_signature_start = pdf.get_y()

    # # Left side - Buyer's Company Signature (Blank box for future use)
    # pdf.set_font(pdf.default_font, "B", 10)
    # pdf.cell(95, 6, "Buyer's Company Signature", border="LRT", ln=0, align="C")

    # # Right side - Our Company Signature
    # pdf.cell(96, 6, "For CM INFOTECH.", border="LRT", ln=1, align="C")

    # # Create the signature boxes with DIFFERENT heights
    # left_signature_box_height = 33
    # right_signature_box_height = 33

    # # Left signature box (Buyer - Blank)
    # pdf.set_font(pdf.default_font, "I", 10)
    # pdf.set_text_color(128, 128, 128)

    # # Check if buyer logo is available
    # buyer_logo_file = invoice_data.get('buyer', {}).get('logo_file')

    # if buyer_logo_file:
    #     try:
    #         # Add buyer logo at the top of the left box
    #         logo_width = 25
    #         logo_x = 10 + (95 - logo_width) / 2
    #         logo_y = pdf.get_y() + 4
            
    #         # Add buyer company logo
    #         pdf.image(buyer_logo_file, x=logo_x, y=logo_y, w=logo_width)
            
    #         # Add buyer company name below logo
    #         pdf.set_xy(10, logo_y + logo_width + 2)
    #         pdf.set_font(pdf.default_font, "B", 9)
    #         pdf.cell(95, 4, invoice_data['buyer']['name'], border=0, ln=1, align="C")
            
    #         # Add signature line and text
    #         pdf.set_xy(10, pdf.get_y() + 8)
    #         pdf.set_font(pdf.default_font, "", 9)
    #         pdf.cell(95, 4, "_________________________", border=0, ln=1, align="C")
    #         pdf.cell(95, 4, "Authorized Signatory", border=0, ln=1, align="C")
            
    #         # Draw the border around everything
    #         pdf.set_xy(10, y_signature_start + 6)
    #         pdf.cell(95, left_signature_box_height, "", border="LRB")
            
    #         # Update Y position after left box
    #         y_after_left_signature = y_signature_start + 6 + left_signature_box_height
            
    #     except Exception as e:
    #         st.warning(f"Could not add buyer logo: {e}")
    #         # Fallback without logo
    #         pdf.multi_cell(95, left_signature_box_height/5, "\n\n(Space for Buyer's Company\nStamp and Signature)", border="LRB", align="C")
    #         y_after_left_signature = pdf.get_y()
    # else:
    #     # No buyer logo available, show original placeholder
    #     pdf.multi_cell(95, left_signature_box_height/5, "\n\n\n(Space for Buyer's Company\nStamp and Signature)", border="LRB", align="C")
    #     y_after_left_signature = pdf.get_y()

    # # Right signature box (Our Company)
    # pdf.set_xy(105, y_signature_start + 5)
    # pdf.set_text_color(0, 0, 0)

    # # Add stamp if available
    # if stamp_file:
    #     try:
    #         stamp_width = 25
    #         stamp_x = 105 + (96 - stamp_width) / 2
    #         stamp_y = pdf.get_y() + 2
    #         pdf.image(stamp_file, x=stamp_x, y=stamp_y, w=stamp_width)
    #     except Exception as e:
    #         st.warning(f"Could not add stamp: {e}")

    # # Position for the signature text in right box
    # pdf.set_xy(105, y_signature_start + 10 + right_signature_box_height - 10)
    # pdf.set_font(pdf.default_font, "B", 10)
    # pdf.cell(96, 5, "Authorized Signatory", border=0, ln=True, align="C")

    # # Draw border for right signature box
    # pdf.set_xy(105, y_signature_start + 6)
    # pdf.cell(96, right_signature_box_height, "", border="LRB")

    # # Set Y position to continue after both signature boxes
    # pdf.set_y(max(y_after_left_signature, y_signature_start + 6 + right_signature_box_height))
    # pdf.ln(6)
    # pdf.set_font(pdf.default_font, "I", 10)
    # pdf.cell(0, 4, "SUBJECT TO AHMEDABAD JURISDICTION", ln=True, align="C")

    # pdf_bytes = pdf.output(dest="S").encode('latin-1') if isinstance(pdf.output(dest="S"), str) else pdf.output(dest="S")
    # return pdf_bytes

# --- PDF Class ---
class PO_PDF(FPDF):
    def __init__(self):
        super().__init__()
        self.set_auto_page_break(auto=False, margin=10)
        self.set_left_margin(15)
        self.set_right_margin(15)
        self.logo_path = os.path.join(os.path.dirname(__file__),"logo_final.jpg")
        font_dir = os.path.join(os.path.dirname(__file__), "fonts")
        try:
            self.add_font("Calibri", "", os.path.join(font_dir, "calibri.ttf"), uni=True)
            self.add_font("Calibri", "B", os.path.join(font_dir, "calibrib.ttf"), uni=True)
            self.add_font("Calibri", "I", os.path.join(font_dir, "calibrii.ttf"), uni=True)
            self.add_font("Calibri", "BI", os.path.join(font_dir, "calibriz.ttf"), uni=True)
            self.default_font = "Calibri"
        except:
            self.default_font = "Helvetica"

        self.website_url = "https://cminfotech.com/"
    def header(self):
        self.ln(5)
        if self.page_no() == 1:
            # Logo (if available)
            self.ln(1)
            if self.logo_path and os.path.exists(self.logo_path):
                self.image(self.logo_path, x=155, y=8, w=50,link=self.website_url)
                # (self.logo_path, x=155, y=8, w=50)
                # (self.logo_path, x=160, y=5.5, w=45,link=self.website_url)
                # self.image(self.logo_path, x=150, y=10, w=40)
            self.ln(4)
            # Title
            self.set_font(self.default_font, "BU", 15)
            self.cell(0, 15, "PURCHASE ORDER", ln=True, align="C")
            self.ln(1)

            # PO info
            self.set_font(self.default_font, "", 12)
            # PO Number (right aligned)
            self.set_xy(140,33)
            self.multi_cell(60,4,
                            f"PO No: {self.sanitize_text(st.session_state.po_number)}\n"
                            f"Date: {self.sanitize_text(st.session_state.po_date)}")
            # self.cell(0, 8, f"PO No: {self.sanitize_text(st.session_state.po_number)}", ln=1, align='R')
            # # Date (right aligned, under PO Number)
            # self.cell(0, 8, f"Date: {self.sanitize_text(st.session_state.po_date)}", ln=0, align='R')
            # self.ln(4)

    def footer(self):
        # Position from bottom (same as invoice)
        self.set_y(-12)
        
        # Horizontal line
        # self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
        # self.ln(2)
        
        # Footer content - Computer generated text
        # self.set_font("Helvetica", "I", 10)
        # self.cell(0, 4, "This is a Computer Generated Quotation", ln=True, align="C")
        
        # Company address
        self.set_font("Helvetica", "", 10)
        self.cell(0, 4, "E/402, Ganesh Glory 11, Near BSNL Office, Jagatpur - Chenpur Road, Jagatpur Village, Ahmedabad - 382481", ln=True, align="C")
        
        # Clickable contact info (same as invoice)
        self.set_font("Helvetica", "U", 10)
        self.set_text_color(0, 0, 255)  # Blue for links
        
        email1 = "info@cminfotech.com"
        phone_number = "+91 873 391 5721"
        website = "www.cminfotech.com"
        
        # Center the contact information
        contact_text = f"{email1} | {phone_number} | {website}"
        contact_width = self.get_string_width(contact_text)
        x_contact = (self.w - contact_width) / 2
        
        self.set_x(x_contact)
        self.cell(self.get_string_width(email1), 4, email1, link=f"mailto:{email1}")
        self.set_x(x_contact + self.get_string_width(email1) + self.get_string_width(" | "))
        self.cell(self.get_string_width(phone_number), 4, phone_number, link=f"tel:{phone_number}")
        self.set_x(x_contact + self.get_string_width(email1) + self.get_string_width(" | ") + self.get_string_width(phone_number) + self.get_string_width(" | "))
        self.cell(self.get_string_width(website), 4, website, link="https://www.cminfotech.com/")
        
        self.set_text_color(0, 0, 0)


    # def footer(self):
    #     self.set_y(-18)
    #     self.set_font(self.default_font, "", 10)
    #     self.multi_cell(0, 4, "E402, Ganesh Glory 11, Near BSNL Office, Jagatpur - Chenpur Road, Ahmedabad - 382481\n", align="C")
    #     self.set_text_color(0, 0, 255)
    #     self.set_font(self.default_font, "U", 10)
    #     # email1 = "cad@cmi.com"
    #     email1 = "info@cminfotech.com "
    #     phone_number =" +91 873 391 5721"
    #     self.set_text_color(0, 0, 255)
    #     self.cell(0, 4, f"{email1} | {phone_number}", ln=True, align="C", link=f"mailto:{email1}")
    #     self.set_x((self.w - 80) / 2)
    #     self.cell(0, 0, "", link=f"tel:{phone_number}")
    #     self.set_x((self.w - 60) / 2)
    #     website ="www.cminfotech.com"
    #     self.set_text_color(0, 0, 255)
    #     self.cell(60, 4, f"{website}", ln=True, align="C", link=website)
    #     self.set_text_color(0, 0, 0)

    def section_title(self, title):
        self.set_font(self.default_font, "B", 12)
        self.cell(0, 6, self.sanitize_text(title), ln=True)
        self.ln(1)

    def sanitize_text(self, text):
        return text.encode('ascii', 'ignore').decode('ascii')
def number_to_words(number):
    """Convert number to words"""
    try:
        from num2words import num2words
        return num2words(number, lang='en_IN').title() + " Rupees Only/-"
    except ImportError:
        # Simple fallback if num2words is not available
        words = f"Rupees {number:,.2f} Only/-"
        return words

# If you don't have num2words installed, you can install it with:
# pip install num2words
def create_po_pdf(po_data, logo_path = "logo_final.jpg"):
    pdf = PO_PDF()
    pdf.logo_path = logo_path
    pdf.add_page()

    
    # Sanitize all input strings
    sanitized_vendor_name = pdf.sanitize_text(po_data['vendor_name'])
    sanitized_vendor_address = pdf.sanitize_text(po_data['vendor_address'])
    sanitized_vendor_contact = pdf.sanitize_text(po_data['vendor_contact'])
    sanitized_vendor_mobile = pdf.sanitize_text(po_data['vendor_mobile'])
    sanitized_gst_no = pdf.sanitize_text(po_data['gst_no'])
    sanitized_pan_no = pdf.sanitize_text(po_data['pan_no'])
    sanitized_msme_no = pdf.sanitize_text(po_data['msme_no'])
    sanitized_bill_to_company = pdf.sanitize_text(po_data['bill_to_company'])
    sanitized_bill_to_address = pdf.sanitize_text(po_data['bill_to_address'])
    sanitized_ship_to_company = pdf.sanitize_text(po_data['ship_to_company'])
    sanitized_ship_to_address = pdf.sanitize_text(po_data['ship_to_address'])
    sanitized_end_company = pdf.sanitize_text(po_data['end_company'])
    sanitized_end_address = pdf.sanitize_text(po_data['end_address'])
    sanitized_end_person = pdf.sanitize_text(po_data['end_person'])
    sanitized_end_mobile = pdf.sanitize_text(po_data['end_mobile'])
    sanitized_end_email = pdf.sanitize_text(po_data['end_email'])
    sanitized_payment_terms = pdf.sanitize_text(po_data['payment_terms'])
    sanitized_delivery_terms = pdf.sanitize_text(po_data['delivery_terms'])
    sanitized_prepared_by = pdf.sanitize_text(po_data['prepared_by'])
    sanitized_authorized_by = pdf.sanitize_text(po_data['authorized_by'])
    sanitized_company_name = pdf.sanitize_text(po_data['company_name'])
    
    # # --- Vendor & Bill/Ship ---
    # pdf.set_font(pdf.default_font, "B", 12)
    # pdf.section_title("To:")
    # pdf.set_font(pdf.default_font, "B", 12)
    # pdf.multi_cell(95, 5, sanitized_vendor_name)
    # pdf.set_font(pdf.default_font, "", 12)
    # pdf.multi_cell(95, 5, f"{sanitized_vendor_address}\nKind Attend: {sanitized_vendor_contact}\nMobile: {sanitized_vendor_mobile}")
    # pdf.ln(5)
    # # pdf.set_xy(110, pdf.get_y() - 20)
    # # pdf.set_font(pdf.default_font, "B", 10)
    # pdf.multi_cell(70, 5, f"Bill To: \n{sanitized_bill_to_company}\n{sanitized_bill_to_address}")
    # pdf.set_xy(125, pdf.get_y() - 25)
    # pdf.multi_cell(0, 5, f"Ship To: \n{sanitized_ship_to_company}\n{sanitized_ship_to_address}")
    # pdf.ln(2)
    # pdf.multi_cell(0, 5, f"GST NO: {sanitized_gst_no}\nPAN NO: {sanitized_pan_no}\nMSME Registration No: {sanitized_msme_no}")
    # pdf.ln(2)
    # --- Vendor & Bill/Ship ---
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.section_title("To:")

    # Vendor Name (Bold)
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.multi_cell(90, 5, sanitized_vendor_name)

    # Vendor Address (Normal)
    pdf.set_font(pdf.default_font, "", 12)
    pdf.multi_cell(90, 5, sanitized_vendor_address)

    # Kind Attend: (Bold label + Normal value)
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.write(5, "Kind Attend: ")
    pdf.set_font(pdf.default_font, "", 12)
    pdf.multi_cell(95, 5, sanitized_vendor_contact)

    # Mobile: (Bold label + Normal value)
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.write(5, "Mobile: ")
    pdf.set_font(pdf.default_font, "", 12)
    pdf.multi_cell(95, 5, sanitized_vendor_mobile)

    pdf.ln(5)

    # Save current Y position
    start_y = pdf.get_y()

    # --- BILL TO (Left Side) ---
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.cell(90, 5, "Bill To:", ln=1)
    # pdf.set_x(10)

    # Bill To - Company Name in Bold
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.multi_cell(90, 5, sanitized_bill_to_company)

    # Bill To - Address in Normal
    # pdf.set_x(10)
    pdf.set_font(pdf.default_font, "", 12)
    pdf.multi_cell(90, 5, sanitized_bill_to_address)

    # Get Y position after Bill To
    y_after_bill = pdf.get_y()

    # --- SHIP TO (Right Side) ---
    pdf.set_xy(110, start_y)
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.cell(90, 5, "Ship To:", ln=1)
    pdf.set_x(110)

    # Ship To - Company Name in Bold
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.multi_cell(90, 5, sanitized_ship_to_company)

    # Ship To - Address in Normal
    pdf.set_x(110)
    pdf.set_font(pdf.default_font, "", 12)
    pdf.multi_cell(90, 5, sanitized_ship_to_address)

    # Get Y position after Ship To
    y_after_ship = pdf.get_y()

    # Set to the maximum Y position
    pdf.set_y(max(y_after_bill, y_after_ship))
    pdf.ln(2)
    # GST NO:
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.write(5, "GST NO: ")
    pdf.set_font(pdf.default_font, "", 12)
    pdf.multi_cell(0, 5, sanitized_gst_no)

    # PAN NO:
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.write(5, "PAN NO: ")
    pdf.set_font(pdf.default_font, "", 12)
    pdf.multi_cell(0, 5, sanitized_pan_no)

    # MSME Registration No:
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.write(5, "MSME Registration No: ")
    pdf.set_font(pdf.default_font, "", 12)
    pdf.multi_cell(0, 5, sanitized_msme_no)

    pdf.ln(2)
#  --- Products Table ---
    col_widths = [51, 27, 30, 27, 15, 30]  # Total = 180mm (exact printable width)
    headers = ["Product", "Basic", "GST TAX @ 18%", "Per Unit Price", "Qty.", "Total"]
    table_font_size = 12

    def draw_fitted_cell(width, height, text, style="", align="R", border=1, fill=False, base_size=table_font_size, min_size=6.5):
        """Render a cell, automatically shrinking font size if text is wider than the cell."""
        size = base_size
        pdf.set_font(pdf.default_font, style, size)
        usable_w = max(width - 2.0, 1.0)
        while size > min_size and pdf.get_string_width(text) > usable_w:
            size -= 0.5
            pdf.set_font(pdf.default_font, style, size)
        pdf.cell(width, height, text, border=border, align=align, fill=fill)
        pdf.set_font(pdf.default_font, style, base_size)

    pdf.set_fill_color(220, 220, 220)
    pdf.set_font(pdf.default_font, "B", table_font_size)
    for h, w in zip(headers, col_widths):
        draw_fitted_cell(w, 7, pdf.sanitize_text(h), style="B", align="C", fill=True)
    pdf.ln()

    pdf.set_font(pdf.default_font, "", table_font_size)
    line_height = 5

    # Calculate total from all products
    products_total = 0
    for p in po_data["products"]:
        gst_amt = p["basic"] * p["gst_percent"] / 100
        per_unit_price = p["basic"] + gst_amt
        total = per_unit_price * p["qty"]
        products_total += total

    # Calculate round off to make final amount whole number
    rounded_total = round(products_total)
    round_off = rounded_total - products_total

    # Now display the products table WITH COMMA FORMATTING
    for p in po_data["products"]:
        gst_amt = p["basic"] * p["gst_percent"] / 100
        per_unit_price = p["basic"] + gst_amt
        total = per_unit_price * p["qty"]
        name = pdf.sanitize_text(p["name"])

        pdf.set_font(pdf.default_font, "", table_font_size)
        num_lines = pdf.multi_cell(col_widths[0], line_height, name, border=0, align="L", split_only=True)
        max_lines = max(len(num_lines), 1)
        row_height = line_height * max_lines

        x_start = pdf.get_x()
        y_start = pdf.get_y()

        pdf.multi_cell(col_widths[0], line_height, name, border=1, align="L")
        actual_row_height = max(pdf.get_y() - y_start, row_height)
        pdf.set_xy(x_start + col_widths[0], y_start)
        draw_fitted_cell(col_widths[1], actual_row_height, f"{p['basic']:,.2f}", style="", align="R")
        draw_fitted_cell(col_widths[2], actual_row_height, f"{gst_amt:,.2f}", style="", align="R")
        draw_fitted_cell(col_widths[3], actual_row_height, f"{per_unit_price:,.2f}", style="", align="R")
        draw_fitted_cell(col_widths[4], actual_row_height, f"{p['qty']:.2f}", style="", align="C")
        draw_fitted_cell(col_widths[5], actual_row_height, f"{total:,.2f}", style="", align="R")
        pdf.set_xy(x_start, y_start + actual_row_height)

    # Round Off Row WITH COMMA FORMATTING
    pdf.set_font(pdf.default_font, "B", table_font_size)
    pdf.cell(sum(col_widths[:-1]), 7, "Round Off", border=1, align="R")
    draw_fitted_cell(col_widths[5], 7, f"{round_off:,.2f}", style="B", align="R")
    pdf.ln()

    # Grand Total Row WITH COMMA FORMATTING
    pdf.set_font(pdf.default_font, "B", table_font_size)
    pdf.cell(sum(col_widths[:-1]), 7, "Final Amount to be Paid", border=1, align="R")
    draw_fitted_cell(col_widths[5], 7, f"{rounded_total:,.2f}", style="B", align="R")
    pdf.ln(4)

    # --- Amount in Words ---
    pdf.ln(5)
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.cell(45, 4, "Amount in Words")
    pdf.cell(5, 4, ":")
    pdf.set_font(pdf.default_font, "", 12)
    pdf.multi_cell(0, 4, pdf.sanitize_text(po_data['amount_words']))
    # pdf.ln(2)

    # --- Terms & Conditions ---
    # pdf.section_title("Terms & Conditions")
    pdf.set_font(pdf.default_font, "B", 12)

    # Taxes
    pdf.cell(45, 5, "Taxes")
    pdf.cell(5, 4, ":")
    pdf.set_font(pdf.default_font, "", 12)
    pdf.multi_cell(0, 5, f"As specified above")

    # Payment
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.cell(45, 5, "Payment")
    pdf.cell(5, 4, ":")
    pdf.set_font(pdf.default_font, "", 12)
    pdf.multi_cell(0, 5, f"{sanitized_payment_terms}")

    # Delivery
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.cell(45, 5, "Delivery")
    pdf.cell(5, 4, ":")
    pdf.set_font(pdf.default_font, "", 12)
    pdf.multi_cell(0, 5, f"{sanitized_delivery_terms}")

    pdf.ln(2)

    # --- End User ---
    pdf.section_title("End User Details")
    pdf.set_font(pdf.default_font, "", 12)

    # Company Name
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.cell(45, 5, "Company Name")
    pdf.cell(5, 4, ":")
    pdf.set_font(pdf.default_font, "", 12)
    pdf.multi_cell(0, 5, f"{sanitized_end_company}")

    # Company Address
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.cell(45, 5, "Company Address")
    pdf.cell(5, 4, ":")
    pdf.set_font(pdf.default_font, "", 12)
    pdf.multi_cell(0, 5, f"{sanitized_end_address}")
    # Authorization Section

    # Contact
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.cell(45, 5, "Contact")
    pdf.cell(5, 4, ":")
    pdf.set_font(pdf.default_font, "", 12)
    pdf.multi_cell(0, 5, f"{sanitized_end_person}")

    pdf.set_font(pdf.default_font, "B", 12)
    pdf.cell(45, 5, "Mobile No:")
    pdf.cell(5, 4, ":")
    pdf.set_font(pdf.default_font, "", 12)
    pdf.multi_cell(0, 5, f"{sanitized_end_mobile}")

    # Email
    pdf.set_font(pdf.default_font, "B", 12)
    pdf.cell(45, 5, "Email")
    pdf.cell(5, 4, ":")
    pdf.set_font(pdf.default_font, "", 12)
    pdf.multi_cell(0, 5, f"{sanitized_end_email}")

    # pdf.ln(2)
    # pdf.set_font(pdf.default_font, "B", 12)
    # pdf.cell(45, 5, "Authorized By")
    # pdf.cell(5, 4, ":")
    # pdf.set_font(pdf.default_font, "", 12)
    # pdf.multi_cell(0, 5, f"{sanitized_authorized_by}")
    

    # --- Footer (Company Name + Stamp) that floats) ---
    pdf.ln(5)
    pdf.set_font(pdf.default_font, "", 12)
    pdf.cell(0, 5, f"For, {sanitized_company_name}", ln=True, border=0, align="L")
    stamp_path = os.path.join(os.path.dirname(__file__), "stamp.jpg")
    if os.path.exists(stamp_path):
        pdf.ln(2)
        pdf.image(stamp_path, x=pdf.get_x(), y=pdf.get_y(), w=25)
        pdf.ln(15)

    pdf_bytes = pdf.output(dest="S").encode('latin-1')
    return pdf_bytes

# --- Utility to safely get string from session_state ---
def safe_str_state(key, default=""):
    """Ensure session_state value exists and is always a string."""
    if key not in st.session_state or not isinstance(st.session_state[key], str):
        st.session_state[key] = str(default)
    return st.session_state[key] 

# --- Image Management Functions ---
def safe_image_path(image_path, default_name):
    """Safely handle image paths, return None if file doesn't exist"""
    if image_path and os.path.exists(image_path):
        return image_path
    else:
        st.sidebar.warning(f"⚠ {default_name} not found")
        return None

def load_images_from_github():
    """Download images from GitHub"""
    logo_path = None
    stamp_path = None
    
    try:
        # Download logo
        logo_response = requests.get(LOGO_URL, timeout=10)
        if logo_response.status_code == 200:
            logo_path = "github_logo.jpg"
            with open(logo_path, "wb") as f:
                f.write(logo_response.content)
        else:
            st.sidebar.warning(f"⚠ Could not load logo from GitHub (Status: {logo_response.status_code})")
    except Exception as e:
        st.sidebar.warning(f"⚠ Logo download failed: {str(e)}")
    
    try:
        # Download stamp
        stamp_response = requests.get(STAMP_URL, timeout=10)
        if stamp_response.status_code == 200:
            stamp_path = "github_stamp.jpg"
            with open(stamp_path, "wb") as f:
                f.write(stamp_response.content)
        else:
            st.sidebar.warning(f"⚠ Could not load stamp from GitHub (Status: {stamp_response.status_code})")
    except Exception as e:
        st.sidebar.warning(f"⚠ Stamp download failed: {str(e)}")
    
    return logo_path, stamp_path

def save_uploaded_file(uploaded_file, filename):
    """Save uploaded file to disk"""
    try:
        with open(filename, "wb") as f:
            f.write(uploaded_file.getbuffer())
        return filename
    except Exception as e:
        st.sidebar.error(f"Error saving {filename}: {str(e)}")
        return None

# --- The main function with Logo/Stamp Management ---
def main():
    st.set_page_config(page_title="Document Generator", page_icon="📑", layout="wide")
    st.title("📑 Document Generator - Invoice, PO & Quotation")

    # --- Logo and Stamp Configuration in Sidebar ---
    st.sidebar.header("📷 Company Branding")
    
    # Option 1: Use GitHub images
    use_github = st.sidebar.checkbox("Use GitHub Images", value=True, 
                                   help="Use logo and stamp from GitHub repository")
    
    # Option 2: Upload custom images
    uploaded_logo = None
    uploaded_stamp = None
    
    if not use_github:
        st.sidebar.subheader("Upload Custom Images")
        uploaded_logo = st.sidebar.file_uploader("Upload Company Logo", 
                                               type=["png", "jpg", "jpeg"], 
                                               key="global_logo")
        uploaded_stamp = st.sidebar.file_uploader("Upload Company Stamp", 
                                                type=["png", "jpg", "jpeg"], 
                                                key="global_stamp")
    
    # Load images based on selection
    global_logo_path = None
    global_stamp_path = None
    
    if use_github:
        with st.sidebar.status("Loading images from GitHub..."):
            global_logo_path, global_stamp_path = load_images_from_github()
            
            if global_logo_path:
                st.sidebar.success("✓ GitHub logo loaded")
            else:
                st.sidebar.error("❌ GitHub logo failed")
                
            if global_stamp_path:
                st.sidebar.success("✓ GitHub stamp loaded")
            else:
                st.sidebar.error("❌ GitHub stamp failed")
    else:
        if uploaded_logo:
            global_logo_path = save_uploaded_file(uploaded_logo, "custom_logo.jpg")
            if global_logo_path:
                st.sidebar.success("✓ Custom logo loaded")
        
        if uploaded_stamp:
            global_stamp_path = save_uploaded_file(uploaded_stamp, "custom_stamp.jpg")
            if global_stamp_path:
                st.sidebar.success("✓ Custom stamp loaded")
    
    # Display image status
    st.sidebar.subheader("Image Status")
    if global_logo_path:
        st.sidebar.info("Logo: ✅ Loaded")
    else:
        st.sidebar.error("Logo: ❌ Not available")
    
    if global_stamp_path:
        st.sidebar.info("Stamp: ✅ Loaded")
    else:
        st.sidebar.error("Stamp: ❌ Not available")

    # Add Data Debug Section
    st.sidebar.header("🔄 Data Debug")
    
    # Force refresh button
    if st.sidebar.button("🔄 Force Refresh All Data", key="force_refresh_all"):
        st.cache_data.clear()
        st.sidebar.success("✅ All caches cleared! Data will reload.")
        st.rerun()
    
    # Check data files button
    if st.sidebar.button("📊 Check Data Files"):
        try:
            # Check vendor.json
            with open('vendor.json', 'r', encoding='utf-8') as f:
                vendor_data = json.load(f)
            st.sidebar.success(f"✅ vendor.json: {len(vendor_data)} vendors")
            if vendor_data:
                first_vendor = list(vendor_data.keys())[0]
                st.sidebar.info(f"First vendor: {first_vendor}")
        except Exception as e:
            st.sidebar.error(f"❌ vendor.json error: {e}")
        
        try:
            # Check endusers.json
            with open('endusers.json', 'r', encoding='utf-8') as f:
                enduser_data = json.load(f)
            st.sidebar.success(f"✅ endusers.json: {len(enduser_data)} end users")
            if enduser_data:
                first_enduser = list(enduser_data.keys())[0]
                st.sidebar.info(f"First end user: {first_enduser}")
        except Exception as e:
            st.sidebar.error(f"❌ endusers.json error: {e}")

    # --- Initialize Session State ---
    # --- Initialize Session State ---
# Quotation session states
    if "quotation_seq" not in st.session_state:
        st.session_state.quotation_seq = get_current_quotation_sequence()
    if "quotation_products" not in st.session_state:
        st.session_state.quotation_products = []
    if "last_quotation_number" not in st.session_state:
        st.session_state.last_quotation_number = ""
    if "quotation_number" not in st.session_state:
        st.session_state.quotation_number = generate_quotation_number("DP", st.session_state.quotation_seq)
    if "current_quote_sales_person" not in st.session_state:
        st.session_state.current_quote_sales_person = "DP"

    # PO session states  
    if "po_seq" not in st.session_state:
        st.session_state.po_seq = get_current_po_sequence()
    if "products" not in st.session_state:
        st.session_state.products = []
    if "company_name" not in st.session_state:
        st.session_state.company_name = "CM INFOTECH"
    if "po_number" not in st.session_state:
        st.session_state.po_number = generate_po_number("CP", st.session_state.po_seq)
    if "po_date" not in st.session_state:
        st.session_state.po_date = datetime.date.today().strftime("%d-%m-%Y")
    if "last_po_number" not in st.session_state:
        st.session_state.last_po_number = ""
    if "current_po_sales_person" not in st.session_state:
        st.session_state.current_po_sales_person = "CP"
    if "current_po_quarter" not in st.session_state:
        st.session_state.current_po_quarter = get_current_quarter()

    # Invoice session states
    if "invoice_seq" not in st.session_state:
        st.session_state.invoice_seq = get_current_invoice_sequence()
    if "invoice_number" not in st.session_state:
        st.session_state.invoice_number = generate_invoice_number(st.session_state.invoice_seq)
    if "last_invoice_number" not in st.session_state:
        st.session_state.last_invoice_number = ""
    if "current_invoice_quarter" not in st.session_state:
        st.session_state.current_invoice_quarter = get_current_quarter()

    # Invoice buyer session states - ADDED
    if "invoice_buyer_company" not in st.session_state:
        st.session_state.invoice_buyer_company = "Baldridge & Associates Pvt Ltd."
    if "invoice_buyer_address" not in st.session_state:
        st.session_state.invoice_buyer_address = "406 Sakar East, Vadodara 390009"
    if "invoice_buyer_gst" not in st.session_state:
        st.session_state.invoice_buyer_gst = "24AAHCB9"
    if "invoice_buyer_mobile" not in st.session_state:
        st.session_state.invoice_buyer_mobile = "98987 91813"
    if "invoice_buyer_email" not in st.session_state:
        st.session_state.invoice_buyer_email = "dmistry@baseengr.com"
    
                #     st.session_state.invoice_buyer_mobile = enduser_data.get("mobile", "")
                # st.session_state.invoice_buyer_email = enduser_data.get("email", "")

    # Vendor session states
    if "po_vendor_name" not in st.session_state:
        st.session_state.po_vendor_name = "Arkance IN Pvt. Ltd."
    if "po_vendor_address" not in st.session_state:
        st.session_state.po_vendor_address = "Unit 801-802, 8th Floor, Tower 1..."
    if "po_vendor_contact" not in st.session_state:
        st.session_state.po_vendor_contact = "Ms/Mr"
    if "po_vendor_mobile" not in st.session_state:
        st.session_state.po_vendor_mobile = "+91 1234567890"
    # GST, PAN, MSME are always CM Infotech's fixed info
    if "po_gst_no" not in st.session_state:
        st.session_state.po_gst_no = "24ANMPP4891R1ZX"
    if "po_pan_no" not in st.session_state:
        st.session_state.po_pan_no = "ANMPP4891R"
    if "po_msme_no" not in st.session_state:
        st.session_state.po_msme_no = "UDYAM-GJ-01-0117646"

    # Quotation end user session states
    if "quote_end_company" not in st.session_state:
        st.session_state.quote_end_company = "Baldridge & Associates Pvt Ltd."
    if "quote_end_address" not in st.session_state:
        st.session_state.quote_end_address = "406 Sakar East, Vadodara 390009"
    if "quote_end_person" not in st.session_state:
        st.session_state.quote_end_person = "Mr. Dev"
    if "quote_end_mobile" not in st.session_state:
        st.session_state.quote_end_mobile = "1234567891"
    if "quote_end_email" not in st.session_state:
        st.session_state.quote_end_email = "info@company.com"
    if "quote_end_gst_no" not in st.session_state:
        st.session_state.quote_end_gst_no = "24AAHCB9"

    # PO end user session states - ADDED
    if "po_end_company" not in st.session_state:
        st.session_state.po_end_company = "Baldridge & Associates Pvt Ltd."
    if "po_end_address" not in st.session_state:
        st.session_state.po_end_address = "406 Sakar East, Vadodara 390009"
    if "po_end_person" not in st.session_state:
        st.session_state.po_end_person = "Mr. Dev"
    if "po_end_mobile" not in st.session_state:
        st.session_state.po_end_mobile = "1234567891"
    if "po_end_email" not in st.session_state:
        st.session_state.po_end_email = "info@company.com"
    if "po_end_gst_no" not in st.session_state:
        st.session_state.po_end_gst_no = "24AAHCB9"

    # PO bill to/ship to session states - ADDED
    if "po_bill_to_company" not in st.session_state:
        st.session_state.po_bill_to_company = "CM INFOTECH"
    if "po_bill_to_address" not in st.session_state:
        st.session_state.po_bill_to_address = "E/402, Ganesh Glory 11, Near BSNL Office, Jagatpur Chenpur Road, Jagatpur Village, Ahmedabad - 382481"
    if "po_ship_to_company" not in st.session_state:
        st.session_state.po_ship_to_company = "CM INFOTECH"
    if "po_ship_to_address" not in st.session_state:
        st.session_state.po_ship_to_address = "E/402, Ganesh Glory 11, Near BSNL Office, Jagatpur Chenpur Road, Jagatpur Village, Ahmedabad - 382481"

    # --- Upload Excel and Load Vendor/End User ---
    uploaded_excel = st.file_uploader("📂 Upload Vendor & End User Excel", type=["xlsx"])

    if uploaded_excel:
        vendors_df = pd.read_excel(uploaded_excel, sheet_name="Vendors", dtype={"Mobile": str})
        endusers_df = pd.read_excel(uploaded_excel, sheet_name="EndUsers")

        st.success("✅ Excel loaded successfully!")

        # --- Select Vendor ---
        vendor_name = st.selectbox("Select Vendor", vendors_df["Vendor Name"].unique())
        vendor = vendors_df[vendors_df["Vendor Name"] == vendor_name].iloc[0]

        # --- Select End User ---
        end_user_name = st.selectbox("Select End User", endusers_df["End User Company"].unique())
        end_user = endusers_df[endusers_df["End User Company"] == end_user_name].iloc[0]

        # --- Clean and Convert Mobile (avoid float or NaN issues) ---
        def safe_strip(value):
            """Safely convert any value to string and strip whitespace."""
            try:
                if pd.isna(value):
                    return ""
                return str(value).split(".")[0].strip()
            except Exception:
                return ""

        vendor_mobile = safe_strip(vendor.get("Mobile", ""))
        End_user_mobile = safe_strip(end_user.get("End Mobile", ""))

        # Save to session_state (so Invoice & PO can use)
        st.session_state.po_vendor_name = vendor["Vendor Name"]
        st.session_state.po_vendor_address = vendor["Vendor Address"]
        st.session_state.po_vendor_contact = vendor["Contact Person"]
        st.session_state.po_vendor_mobile = vendor_mobile
        st.session_state.po_end_company = end_user["End User Company"]
        st.session_state.po_end_address = end_user["End User Address"]
        st.session_state.po_end_person = end_user["End User Contact"]
        st.session_state.po_end_mobile = End_user_mobile
        st.session_state.po_end_email = end_user["End User Email"]
        st.session_state.po_end_gst_no = end_user["GST NO"]

        st.info("Vendor & End User details auto-filled from Excel ✅")

    # Create tabs for different document types
    tab1, tab2, tab3 = st.tabs(["Quotation Generator", "Purchase Order Generator", "Tax Invoice Generator"])

    # --- Tab 1: Quotation Generator ---
    with tab1:
        if global_logo_path and os.path.exists(global_logo_path):
            st.image(global_logo_path, width=150)
            st.markdown("### Quotation Generator")
        else:
            st.header("Quotation Generator")  
        
        today = datetime.date.today()
        current_quarter = get_current_quarter()
        
        # Sales Person Selection - ONLY ONE SELECTION
        st.sidebar.header("Quotation Settings")
        sales_person = st.sidebar.selectbox("Select Sales Person", 
                                        options=list(SALES_PERSON_MAPPING.keys()), 
                                        format_func=lambda x: f"{x} - {SALES_PERSON_MAPPING[x]['name']}",
                                        key="quote_sales_person")
        
        # Get current sales person info
        current_sales_person_info = SALES_PERSON_MAPPING.get(sales_person, SALES_PERSON_MAPPING['DP'])
        
        # Generate quotation number based on selected sales person
        def get_quotation_number():
            if st.session_state.last_quotation_number:
                try:
                    last_prefix, last_sales_person, last_quarter, last_date, last_year_range, last_sequence = parse_quotation_number(st.session_state.last_quotation_number)
                    
                    if last_sales_person == sales_person and last_quarter == current_quarter:
                        next_sequence = get_next_sequence_number(st.session_state.last_quotation_number)
                        return generate_quotation_number(sales_person, next_sequence)
                    else:
                        return generate_quotation_number(sales_person, 1)
                except:
                    return generate_quotation_number(sales_person, st.session_state.quotation_seq)
            else:
                return generate_quotation_number(sales_person, st.session_state.quotation_seq)
        
        # Initialize or update quotation number when sales person changes
        if "current_quote_sales_person" not in st.session_state:
            st.session_state.current_quote_sales_person = sales_person
            st.session_state.quotation_number = get_quotation_number()
        
        # Update quotation number if sales person changes or quarter changes
        if (st.session_state.current_quote_sales_person != sales_person or 
            st.session_state.get('current_quarter', '') != current_quarter):
            st.session_state.current_quote_sales_person = sales_person
            st.session_state.current_quarter = current_quarter
            st.session_state.quotation_number = get_quotation_number()
        
        # Display current sales person info
        st.sidebar.info(f"**Current Sales Person:** {current_sales_person_info['name']}")
        st.sidebar.info(f"**Current Quarter:** {current_quarter}")
        
        # Show auto-generated breakdown
        try:
            prefix, current_sp, quarter, date_part, year_range, sequence = parse_quotation_number(st.session_state.quotation_number)
            st.sidebar.success(f"**Auto-generated Quotation Number**")
            st.sidebar.info(f"**Format:** {current_sp}/{quarter}/{date_part}/{year_range}_{sequence}")
        except:
            st.sidebar.warning("Could not parse quotation number")
        
        # Editable quotation number WITHOUT sales person selection
        st.sidebar.subheader("Quotation Number Editor")
        
        # Parse current quotation number for editing
        try:
            current_prefix, current_sp, current_q, current_date, current_year_range, current_seq = parse_quotation_number(st.session_state.quotation_number)
            
            # Create editable components (NO SALES PERSON SELECTION)
            col1, col2, col3, col4 = st.sidebar.columns([1, 2, 2, 1])
            
            with col1:
                st.text_input("Sales Person", value=current_sp, key="quote_sp_display", disabled=True)
            
            with col2:
                new_date = st.text_input("Date", value=current_date, key="quote_date_edit")
            
            with col3:
                new_year_range = st.text_input("Year Range", value=current_year_range, key="quote_year_edit")
            
            with col4:
                new_sequence = st.number_input("Sequence", 
                                            min_value=1, 
                                            value=int(current_seq), 
                                            step=1,
                                            key="quote_seq_edit")
            
            # Construct new quotation number using the SELECTED sales person, not the edited one
            new_quotation_number = f"CMI/{sales_person}/{current_q}/{new_date}/{new_year_range}_{new_sequence:03d}"
            
            # Update if changed
            if new_quotation_number != st.session_state.quotation_number:
                st.session_state.quotation_number = new_quotation_number
                
        except Exception as e:
            st.sidebar.error(f"Error parsing quotation number: {e}")
            st.session_state.quotation_number = generate_quotation_number(sales_person, st.session_state.quotation_seq)
        
        # Display final quotation number
        st.sidebar.code(st.session_state.quotation_number)
        
        quotation_auto_increment = st.sidebar.checkbox("Auto-increment Sequence", value=True, key="quote_auto_increment")
        
        if st.sidebar.button("Reset to Auto-generate", use_container_width=True):
            st.session_state.quotation_seq = 1
            st.session_state.last_quotation_number = ""
            st.session_state.quotation_number = get_quotation_number()
            st.sidebar.success("Quotation number reset to auto-generated")
            st.rerun()
        
        # Main form
        col1, col2 = st.columns([1, 1])
        
        with col1:
            st.header("Recipient Details")
            
            # REPLACE VENDOR DROPDOWN WITH END USER DROPDOWN
            # Track selection changes for Quotation End User
            if 'prev_enduser_quote' not in st.session_state:
                st.session_state.prev_enduser_quote = "Select End User"
            if 'prev_contact_quote' not in st.session_state:
                st.session_state.prev_contact_quote = ""

            selected_enduser_quote = st.selectbox(
                "Select Company", 
                options=get_enduser_dropdown_options(),
                key="enduser_dropdown_quote"
            )
            
            # UPDATE END USER FIELDS WHEN DROPDOWN SELECTION CHANGES FOR QUOTATION
            enduser_changed = selected_enduser_quote != st.session_state.prev_enduser_quote
            if enduser_changed:
                st.session_state.prev_enduser_quote = selected_enduser_quote
                st.session_state.prev_contact_quote = "" # Reset contact tracker on company change
                
            enduser_data = END_USER_DATABASE.get(selected_enduser_quote, {}) if selected_enduser_quote != "Select End User" else {}
            contacts = get_contacts_list(enduser_data)
            contact_names = get_contact_dropdown_options(contacts)
            
            # Contact person dropdown
            selected_contact_quote = st.selectbox(
                "Select Contact Person",
                options=contact_names,
                key="contact_dropdown_quote"
            )
            contact_changed = selected_contact_quote != st.session_state.prev_contact_quote

            if enduser_changed or contact_changed:
                st.session_state.prev_contact_quote = selected_contact_quote
                contact_idx = contact_names.index(selected_contact_quote) if selected_contact_quote in contact_names else 0
                
                if selected_enduser_quote != "Select End User":
                    st.session_state.quote_end_company = selected_enduser_quote
                    st.session_state.quote_end_address = enduser_data.get("address", "")
                    st.session_state.quote_end_gst_no = enduser_data.get("gst_no", "")
                    
                    if contacts and contact_idx < len(contacts):
                        sel_contact = contacts[contact_idx]
                        st.session_state.quote_end_person = sel_contact.get("name", "")
                        st.session_state.quote_end_mobile = sel_contact.get("mobile", "")
                        st.session_state.quote_end_email = sel_contact.get("email", "")
                    else:
                        st.session_state.quote_end_person = ""
                        st.session_state.quote_end_mobile = ""
                        st.session_state.quote_end_email = ""
                st.rerun()
            
            # UPDATE TEXT INPUT FIELDS TO USE END USER DATA INSTEAD OF VENDOR DATA
            vendor_name = st.text_input("Company Name", key="quote_end_company")
            vendor_address = st.text_area("Company Address", key="quote_end_address")
            vendor_email = st.text_input("Email", key="quote_end_email")
            vendor_contact = st.text_input("Contact Person (Kind Attention)", key="quote_end_person")
            vendor_mobile = st.text_input("Mobile", key="quote_end_mobile")
            
            # You can also add GST field if needed
            vendor_gst = st.text_input("GST No (Optional)", key="quote_end_gst_no")

            st.header("Quotation Details")
            price_validity = st.text_input("Price Validity", "10 days from Quotation date", key="quote_price_validity")
            subject_line = st.text_input("Subject", "Proposal for Adobe Commercial Software License", key="quote_subject")
            intro_paragraphs_1 = st.text_area("Introduction Paragraph",
            """This is with reference to your requirement for Adobe Software. It gives us great pleasure to know that we are being considered by you and are invited to fulfill the requirements of your organization. """,
            key="quote_intro"
            )

        
        with col2:
            st.header("Products & Services")
            
            # Add input fields for both annexure and quotation title
            col_annexure, col_title = st.columns(2)
            
            with col_annexure:
                annexure_text = st.text_input(
                    "Annexure Text", 
                    "Annexure I - Commercials", 
                    key="quote_annexure_input",
                    help="Enter annexure text (e.g., Annexure I - Commercials, Annexure II - Terms)"
                )
            
            with col_title:
                quotation_title = st.text_input(
                    "Quotation Title", 
                    "Quotation for Adobe Software", 
                    key="quote_title_input",
                    help="Enter the main title that will appear below annexure"
                )
            
            # --- SAME PRODUCT SELECTION LOGIC AS PO ---
            st.subheader("Add Products")
            selected_product = st.selectbox("Select from Catalog", [""] + list(PRODUCT_CATALOG.keys()), key="quote_product_select_catalog")
            
            if st.button("➕ Add Selected Product", key="quote_add_selected_product"):
                if selected_product:
                    details = PRODUCT_CATALOG[selected_product]
                    st.session_state.quotation_products.append({
                        "name": selected_product,
                        "basic": details["basic"],
                        "gst_percent": details["gst_percent"],
                        "qty": 1.0,
                    })
                    st.success(f"{selected_product} added!")
            
            if st.button("➕ Add Empty Product", key="quote_add_empty_product"):
                st.session_state.quotation_products.append({"name": "New Product", "basic": 0.0, "gst_percent": 18.0, "qty": 1.0})

            # Display current products with EDITABLE fields (same as PO)
            st.subheader("Current Products")
            for i, p in enumerate(st.session_state.quotation_products):
                with st.expander(f"Product {i+1}: {p['name']}", expanded=i == 0):
                    st.session_state.quotation_products[i]["name"] = st.text_input("Name", p["name"], key=f"quote_name_{i}")
                    st.session_state.quotation_products[i]["basic"] = st.number_input("Basic (₹)", p["basic"], format="%.2f", key=f"quote_basic_{i}")
                    st.session_state.quotation_products[i]["gst_percent"] = st.number_input("GST %", p["gst_percent"], format="%.1f", key=f"quote_gst_{i}")
                    st.session_state.quotation_products[i]["qty"] = st.number_input("Qty", p["qty"], format="%.2f", key=f"quote_qty_{i}")
                    
                    # Special Price - LARGE VISIBLE TOGGLE with styled container
                    st.markdown("---")
                    use_special = st.toggle(
                        "💰 ENABLE SPECIAL PRICE",
                        value=p.get("use_special_price", False),
                        key=f"quote_use_sp_{i}",
                        help="Turn ON to offer a special/discounted price for this product"
                    )
                    st.session_state.quotation_products[i]["use_special_price"] = use_special
                    if use_special:
                        st.success("✅ Special Price is ENABLED for this product")
                        sp_val = p.get("special_price", p["basic"])
                        st.session_state.quotation_products[i]["special_price"] = st.number_input(
                            "💲 Enter Special Price (₹)", value=float(sp_val), format="%.2f", key=f"quote_sp_{i}",
                            help="Enter the special price. GST will be calculated on this price instead of the basic price."
                        )
                    else:
                        st.session_state.quotation_products[i]["special_price"] = 0.0
                    st.markdown("---")
                    
                    if st.button("❌ Remove Product", key=f"quote_remove_{i}"):
                        st.session_state.quotation_products.pop(i)
                        st.rerun()
        
        # Preview and Generate Section
        st.header("Preview & Generate Quotation")
        
        # Show the current quotation number prominently with sales person info
        st.info(f"**Quotation Number:** {st.session_state.quotation_number}")
        st.info(f"**Sales Person:** {current_sales_person_info['name']} ({sales_person}) - {current_sales_person_info['email']}")
        
        # Calculate totals (uses special price when enabled)
        totals = calculate_quotation_totals(st.session_state.quotation_products)
        
        # Use the totals from the proper calculation function
        total_base = totals["total_base"]
        total_gst = totals["total_gst"]
        grand_total = total_base + total_gst
        amount_words = num2words(grand_total, to="currency", currency="INR").title()
        
        # Check if any product uses special price
        any_special = any(p.get("use_special_price", False) and p.get("special_price", 0) > 0 
                          for p in st.session_state.quotation_products)
        if any_special:
            st.info("💰 **Special Pricing active** — the quotation PDF will include a Special Price column.")
        
        col3, col4, col5 = st.columns(3)
        with col3:
            st.metric("Total Base Amount", f"₹{total_base:,.2f}")
        with col4:
            st.metric("Total GST", f"₹{total_gst:,.2f}")
        with col5:
            st.metric("Grand Total", f"₹{grand_total:,.2f}")
        
        # Use global images
        st.subheader("Company Branding")
        st.info("Using global logo and stamp from sidebar settings")
        logo_path = global_logo_path
        stamp_path = global_stamp_path

        if not logo_path:
            st.warning("⚠ No company logo available")
        if not stamp_path:
            st.warning("⚠ No company stamp available")
        
        if st.button("Generate Quotation PDF", type="primary", use_container_width=True, key="generate_quote"):
            if not st.session_state.quotation_products:
                st.error("Please add at least one product to generate the quotation.")
            else:
                # Calculate total from all products (same as PO logic)
                products_total = 0

                for p in st.session_state.quotation_products:

                    use_special = (
                        p.get("use_special_price", False)
                        and p.get("special_price", 0) > 0
                    )

                    effective_price = (
                        p["special_price"] if use_special else p["basic"]
                    )

                    gst_amt = effective_price * p["gst_percent"] / 100
                    per_unit_price = effective_price + gst_amt
                    total = per_unit_price * p["qty"]

                    products_total += total

                # Calculate round off to make final amount whole number (same as PO)
                rounded_total = round(products_total)
                round_off = rounded_total - products_total

                # Update grand_total and amount_words with rounded amount
                grand_total = rounded_total
                amount_words = number_to_words(rounded_total)

                # Determine if any product uses special pricing
                has_special_price = any(
                    p.get("use_special_price", False) and p.get("special_price", 0) > 0
                    for p in st.session_state.quotation_products
                )

                quotation_data = {
                    "quotation_number": st.session_state.quotation_number,
                    "quotation_date": today.strftime("%d-%m-%Y"),
                    "vendor_name": vendor_name,
                    "vendor_address": vendor_address,
                    "vendor_email": vendor_email,
                    "vendor_contact": vendor_contact,
                    "vendor_mobile": vendor_mobile,
                    "products": st.session_state.quotation_products,
                    "price_validity": price_validity,
                    "grand_total": grand_total,
                    "round_off": round_off,
                    "amount_words": amount_words,
                    "subject": subject_line,
                    "intro_paragraph": intro_paragraphs_1,
                    "product_name": selected_product if selected_product else "Software",   
                    "sales_person_code": sales_person,  
                    "annexure_text": annexure_text,  
                    "quotation_title": quotation_title,
                    "has_special_price": has_special_price
                }
                
                try:
                    pdf_bytes = create_quotation_pdf(quotation_data, logo_path, stamp_path)
                    
                    # Store the last quotation number for sequence tracking
                    st.session_state.last_quotation_number = st.session_state.quotation_number
                    
                    # Auto-increment for next quotation
                    if quotation_auto_increment:
                        next_sequence = get_next_quotation_sequence()
                        st.session_state.quotation_seq = next_sequence
                    
                    st.success("✅ Quotation generated successfully!")
                    st.info(f"📧 Sales Person: {current_sales_person_info['name']}")
                    
                    # Download button
                    st.download_button(
                        "⬇ Download Quotation PDF",
                        data=pdf_bytes,
                        file_name=f"{vendor_name}_{st.session_state.quotation_number.replace('/', '_')}.pdf",
                        mime="application/pdf",
                        use_container_width=True
                    )
                    
                except Exception as e:
                    st.error(f"Error generating PDF: {str(e)}")

                
    # --- Tab 2: Purchase Order Generator ---
    with tab2:
        if global_logo_path and os.path.exists(global_logo_path):
            st.image(global_logo_path, width=150)
            st.markdown("### Purchase Order Generator")
        else:
            st.header("Purchase Order Generator")  
        
        today = datetime.date.today()
        current_quarter = get_current_quarter()
        
        # PO Settings in sidebar for this tab
        st.sidebar.header("PO Settings")
        
        # Sales Person Selection for PO
        po_sales_person = st.sidebar.selectbox("Select Sales Person", 
                                            options=list(SALES_PERSON_MAPPING.keys()), 
                                            format_func=lambda x: f"{x} - {SALES_PERSON_MAPPING[x]['name']}",
                                            key="po_sales_person_select")
        
        # Get current sales person info
        current_sales_person_info = SALES_PERSON_MAPPING.get(po_sales_person, SALES_PERSON_MAPPING['CP'])
        
        # Generate PO number based on selected sales person
        def get_po_number():
            if st.session_state.last_po_number:
                try:
                    last_prefix, last_sales_person, last_year, last_quarter, last_sequence = parse_po_number(st.session_state.last_po_number)
                    
                    if last_sales_person == po_sales_person and last_quarter == current_quarter:
                        next_sequence = get_next_sequence_number_po(st.session_state.last_po_number)
                        return generate_po_number(po_sales_person, next_sequence)
                    else:
                        return generate_po_number(po_sales_person, 1)
                except:
                    return generate_po_number(po_sales_person, st.session_state.po_seq)
            else:
                return generate_po_number(po_sales_person, st.session_state.po_seq)
        
        # Initialize or update PO number when sales person changes
        if "current_po_sales_person" not in st.session_state:
            st.session_state.current_po_sales_person = po_sales_person
            st.session_state.po_number = get_po_number()
        
        # Update PO number if sales person changes or quarter changes
        if (st.session_state.current_po_sales_person != po_sales_person or 
            st.session_state.get('current_po_quarter', '') != current_quarter):
            st.session_state.current_po_sales_person = po_sales_person
            st.session_state.current_po_quarter = current_quarter
            st.session_state.po_number = get_po_number()
        
        # Display current sales person info
        st.sidebar.info(f"**Current Sales Person:** {current_sales_person_info['name']}")
        st.sidebar.info(f"**Current Quarter:** {current_quarter}")
        
        # Show auto-generated breakdown
        try:
            prefix, current_sp, year, quarter, sequence = parse_po_number(st.session_state.po_number)
            st.sidebar.success(f"**Auto-generated PO Number**")
            st.sidebar.info(f"**Format:** {current_sp}/{year}/{quarter}_{sequence}")
        except:
            st.sidebar.warning("Could not parse PO number")
        
        # Editable PO number WITH sales person selection
        st.sidebar.subheader("PO Number Editor")
        
        # Parse current PO number for editing
        try:
            current_prefix, current_sp, current_year, current_q, current_seq = parse_po_number(st.session_state.po_number)
            
            # Create editable components
            col1, col2, col3, col4 = st.sidebar.columns([1, 2, 2, 1])
            
            with col1:
                st.text_input("Sales Person", value=current_sp, key="po_sp_display", disabled=True)
            
            with col2:
                new_year = st.text_input("Year", value=current_year, key="po_year_edit")
            
            with col3:
                new_quarter = st.text_input("Quarter", value=current_q, key="po_quarter_edit")
            
            with col4:
                new_sequence = st.number_input("Sequence", 
                                            min_value=1, 
                                            value=int(current_seq), 
                                            step=1,
                                            key="po_seq_edit")
            
            # Construct new PO number using the SELECTED sales person, not the edited one
            new_po_number = f"CMI/{po_sales_person}/{new_year}/{new_quarter}_{new_sequence:03d}"
            
            # Update if changed
            if new_po_number != st.session_state.po_number:
                st.session_state.po_number = new_po_number
                
        except Exception as e:
            st.sidebar.error(f"Error parsing PO number: {e}")
            st.session_state.po_number = generate_po_number(po_sales_person, st.session_state.po_seq)
        
        # Display final PO number
        st.sidebar.code(st.session_state.po_number)
        
        po_auto_increment = st.sidebar.checkbox("Auto-increment Sequence", value=True, key="po_auto_increment_checkbox")
        
        if st.sidebar.button("Reset to Auto-generate", use_container_width=True, key="po_reset_auto_generate"):
            st.session_state.po_seq = 1
            st.session_state.last_po_number = ""
            st.session_state.po_number = get_po_number()
            st.sidebar.success("PO number reset to auto-generated")
            st.rerun()
        
        # Add Force Refresh Vendor Data button in PO tab sidebar
        if st.sidebar.button("🔄 Force Refresh Vendor Data", key="force_refresh_vendor_po"):
            st.cache_data.clear()
            st.sidebar.success("✅ Vendor data cache cleared!")
            st.rerun()
        
        # Single tab with two columns
        col1, col2 = st.columns(2)
        
        with col1:
            st.subheader("Vendor & End User Details")
            
            # Vendor Selection - SHOW DEBUG INFO
            vendor_options = get_vendor_dropdown_options()
            st.sidebar.info(f"Vendor dropdown options: {len(vendor_options)} items")
            
            # Track selection changes for PO Vendor
            if 'prev_vendor_po' not in st.session_state:
                st.session_state.prev_vendor_po = "Select Vendor"
            if 'prev_vendor_contact_po' not in st.session_state:
                st.session_state.prev_vendor_contact_po = ""

            selected_vendor = st.selectbox(
                "Select Vendor", 
                options=vendor_options,
                key="vendor_dropdown_po"
            )
            
            # UPDATE VENDOR FIELDS WHEN DROPDOWN SELECTION CHANGES
            vendor_changed = selected_vendor != st.session_state.prev_vendor_po
            if vendor_changed:
                st.session_state.prev_vendor_po = selected_vendor
                st.session_state.prev_vendor_contact_po = ""
                
            vendor_data = VENDOR_DATABASE.get(selected_vendor, {}) if selected_vendor != "Select Vendor" else {}
            contacts = get_contacts_list(vendor_data)
            contact_names = get_contact_dropdown_options(contacts)
            
            # Contact person dropdown for vendor
            selected_vendor_contact = st.selectbox(
                "Select Vendor Contact",
                options=contact_names,
                key="vendor_contact_dropdown_po"
            )
            vendor_contact_changed = selected_vendor_contact != st.session_state.prev_vendor_contact_po

            if vendor_changed or vendor_contact_changed:
                st.session_state.prev_vendor_contact_po = selected_vendor_contact
                contact_idx = contact_names.index(selected_vendor_contact) if selected_vendor_contact in contact_names else 0
                
                if selected_vendor != "Select Vendor":
                    st.session_state.po_vendor_name = selected_vendor
                    st.session_state.po_vendor_address = vendor_data.get("address", "")
                    # GST, PAN, MSME are CM Infotech's own info - do not overwrite with vendor data
                    # st.session_state.po_gst_no = vendor_data.get("gst_no", "")
                    # st.session_state.po_pan_no = vendor_data.get("pan_no", "")
                    # st.session_state.po_msme_no = vendor_data.get("msme_no", "")
                    
                    if contacts and contact_idx < len(contacts):
                        sel_contact = contacts[contact_idx]
                        st.session_state.po_vendor_contact = sel_contact.get("name", "")
                        st.session_state.po_vendor_mobile = sel_contact.get("mobile", "")
                    else:
                        st.session_state.po_vendor_contact = ""
                        st.session_state.po_vendor_mobile = ""
                st.rerun()
            
            st.subheader("Vendor Details")
            vendor_name = st.text_input(
                "Vendor Name",
                key="po_vendor_name"
            )
            vendor_address = st.text_area(
                "Vendor Address",
                key="po_vendor_address"
            )
            vendor_contact = st.text_input(
                "Contact Person",
                key="po_vendor_contact"
            )
            vendor_mobile = st.text_input(
                "Mobile",
                key="po_vendor_mobile"
            )
            
            st.subheader("End User Details")
            
            # End User Dropdown
            # Track selection changes for PO End User
            if 'prev_enduser_po' not in st.session_state:
                st.session_state.prev_enduser_po = "Select End User"
            if 'prev_enduser_contact_po' not in st.session_state:
                st.session_state.prev_enduser_contact_po = ""

            selected_enduser = st.selectbox(
                "Select End User", 
                options=get_enduser_dropdown_options(),
                key="enduser_dropdown_po"
            )
            
            # Update end user fields when dropdown selection changes
            enduser_po_changed = selected_enduser != st.session_state.prev_enduser_po
            if enduser_po_changed:
                st.session_state.prev_enduser_po = selected_enduser
                st.session_state.prev_enduser_contact_po = ""
                
            enduser_data = END_USER_DATABASE.get(selected_enduser, {}) if selected_enduser != "Select End User" else {}
            contacts = get_contacts_list(enduser_data)
            contact_names = get_contact_dropdown_options(contacts)
            
            # Contact person dropdown for end user
            selected_enduser_contact = st.selectbox(
                "Select End User Contact",
                options=contact_names,
                key="enduser_contact_dropdown_po"
            )
            enduser_contact_changed = selected_enduser_contact != st.session_state.prev_enduser_contact_po

            if enduser_po_changed or enduser_contact_changed:
                st.session_state.prev_enduser_contact_po = selected_enduser_contact
                contact_idx = contact_names.index(selected_enduser_contact) if selected_enduser_contact in contact_names else 0
                
                if selected_enduser != "Select End User":
                    st.session_state.po_end_company = selected_enduser
                    st.session_state.po_end_address = enduser_data.get("address", "")
                    st.session_state.po_end_gst_no = enduser_data.get("gst_no", "")
                    
                    if contacts and contact_idx < len(contacts):
                        sel_contact = contacts[contact_idx]
                        st.session_state.po_end_person = sel_contact.get("name", "")
                        st.session_state.po_end_mobile = sel_contact.get("mobile", "")
                        st.session_state.po_end_email = sel_contact.get("email", "")
                    else:
                        st.session_state.po_end_person = ""
                        st.session_state.po_end_mobile = ""
                        st.session_state.po_end_email = ""
                st.rerun()
            
            end_company = st.text_input(
                "End User Company",
                key="po_end_company"
            )
            end_address = st.text_area(
                "End User Address",
                key="po_end_address"
            )
            end_person = st.text_input(
                "End User Contact",
                key="po_end_person"
            )
            end_mobile = st.text_input(
                "End Mobile",
                key="po_end_mobile"
            )
            end_email = st.text_input(
                "End User Email",
                key="po_end_email"
            )
            
            # Products Section under End User
            st.subheader("Products")
            selected_product = st.selectbox("Select from Catalog", [""] + list(PRODUCT_CATALOG.keys()), key="po_product_select_catalog")
            
            col_add1, col_add2 = st.columns(2)
            with col_add1:
                if st.button("➕ Add Selected Product", key="po_add_selected_product", use_container_width=True):
                    if selected_product:
                        details = PRODUCT_CATALOG[selected_product]
                        st.session_state.products.append({
                            "name": selected_product,
                            "basic": details["basic"],
                            "gst_percent": details["gst_percent"],
                            "qty": 1.0,
                        })
                        st.success(f"{selected_product} added!")
                        st.rerun()
            with col_add2:
                if st.button("➕ Add Empty Product", key="po_add_empty_product", use_container_width=True):
                    st.session_state.products.append({"name": "New Product", "basic": 0.0, "gst_percent": 18.0, "qty": 1.0})
                    st.rerun()

            # Display products
            for i, p in enumerate(st.session_state.products):
                with st.expander(f"Product {i+1}: {p['name']}", expanded=True):
                    col_prod1, col_prod2, col_prod3, col_prod4 = st.columns([3, 2, 2, 1])
                    with col_prod1:
                        st.session_state.products[i]["name"] = st.text_input("Name", p["name"], key=f"po_name_{i}")
                    with col_prod2:
                        st.session_state.products[i]["basic"] = st.number_input("Basic (₹)", p["basic"], format="%.2f", key=f"po_basic_{i}")
                    with col_prod3:
                        st.session_state.products[i]["gst_percent"] = st.number_input("GST %", p["gst_percent"], format="%.1f", key=f"po_gst_{i}")
                    with col_prod4:
                        st.session_state.products[i]["qty"] = st.number_input("Qty", p["qty"], format="%.2f", key=f"po_qty_{i}")
                    if st.button("Remove", key=f"po_remove_{i}", use_container_width=True):
                        st.session_state.products.pop(i)
                        st.rerun()

        with col2:
            st.subheader("Company & Tax Details")
            
            # Company Details
            bill_to_company = st.text_input(
                "Bill To",
                value=safe_str_state("po_bill_to_company", "CM INFOTECH"),
                key="po_bill_to_company_input"
            )
            bill_to_address = st.text_area(
                "Bill To Address",
                value=safe_str_state("po_bill_to_address", "E/402, Ganesh Glory 11, Near BSNL Office, Jagatpur Chenpur Road, Jagatpur Village, Ahmedabad - 382481"),
                key="po_bill_to_address_input"
            )
            ship_to_company = st.text_input(
                "Ship To",
                value=safe_str_state("po_ship_to_company", "CM INFOTECH"),
                key="po_ship_to_company_input"
            )
            ship_to_address = st.text_area(
                "Ship To Address",
                value=safe_str_state("po_ship_to_address", "E/402, Ganesh Glory 11, Near BSNL Office, Jagatpur Chenpur Road, Jagatpur Village, Ahmedabad - 382481"),
                key="po_ship_to_address_input"
            )
            gst_no = st.text_input(
                "GST No",
                key="po_gst_no"
            )
            pan_no = st.text_input(
                "PAN No",
                key="po_pan_no"
            )
            msme_no = st.text_input(
                "MSME No",
                key="po_msme_no"
            )
            
            # Terms & Authorization
            st.subheader("Terms & Authorization")
            payment_terms = st.text_input("Payment Terms", "30 Days from Invoice date.", key="po_payment_terms_input")
            delivery_days = st.number_input("Delivery (Days)", min_value=1, value=2, key="po_delivery_days_input")
            delivery_terms = st.text_input("Delivery Terms", f"Within {delivery_days} Days.", key="po_delivery_terms_input")
            prepared_by = st.text_input("Prepared By", "Finance Department", key="po_prepared_by_input")
            authorized_by = st.text_input("Authorized By", "CM INFOTECH", key="po_authorized_by_input")
            
            # Preview & Generate Section under Terms & Authorization
            st.subheader("Preview & Generate")
            
            # Show the current PO number prominently with sales person info
            st.info(f"**PO Number:** {st.session_state.po_number}")
            st.info(f"**Sales Person:** {current_sales_person_info['name']} ({po_sales_person}) - {current_sales_person_info['email']}")
            
            total_base = sum(p["basic"] * p["qty"] for p in st.session_state.products)
            total_gst = sum(p["basic"] * p["gst_percent"] / 100 * p["qty"] for p in st.session_state.products)
            grand_total = total_base + total_gst
            amount_words = num2words(grand_total, to="currency", currency="INR").title()
            st.metric("Grand Total", f"₹{grand_total:,.2f}")

            # Use global logo
            logo_path = global_logo_path
            if not logo_path:
                st.warning("No company logo available. Please upload one in the sidebar.")
            
            if st.button("Generate PO", type="primary", key="po_generate_button", use_container_width=True):
                # Calculate total from all products
                products_total = 0
                for p in st.session_state.products:
                    gst_amt = p["basic"] * p["gst_percent"] / 100
                    per_unit_price = p["basic"] + gst_amt
                    total = per_unit_price * p["qty"]
                    products_total += total

                # Calculate round off to make final amount whole number
                rounded_total = round(products_total)
                round_off = rounded_total - products_total

                # Update grand_total and amount_words with rounded amount
                grand_total = rounded_total
                amount_words = number_to_words(rounded_total)

                po_data = {
                    "po_number": st.session_state.po_number,
                    "po_date": st.session_state.po_date,
                    "vendor_name": vendor_name,
                    "vendor_address": vendor_address,
                    "vendor_contact": vendor_contact,
                    "vendor_mobile": vendor_mobile,
                    "gst_no": gst_no,
                    "pan_no": pan_no,
                    "msme_no": msme_no,
                    "bill_to_company": bill_to_company,
                    "bill_to_address": bill_to_address,
                    "ship_to_company": ship_to_company,
                    "ship_to_address": ship_to_address,
                    "end_company": end_company,
                    "end_address": end_address,
                    "end_person": end_person,
                    "end_mobile": end_mobile,
                    "end_email": end_email,
                    "products": st.session_state.products,
                    "grand_total": grand_total,
                    "amount_words": amount_words,
                    "payment_terms": payment_terms,
                    "delivery_terms": delivery_terms,
                    "prepared_by": prepared_by,
                    "authorized_by": authorized_by,
                    "company_name": st.session_state.company_name
                }

                pdf_bytes = create_po_pdf(po_data, logo_path)
                # Store the last PO number for sequence tracking
                st.session_state.last_po_number = st.session_state.po_number
                
                # Auto-increment for next PO
                if po_auto_increment:
                    next_sequence = get_next_po_sequence()
                    st.session_state.po_seq = next_sequence

                st.success("Purchase Order generated!")
                st.info(f"📧 Sales Person: {current_sales_person_info['name']}")
                
                st.download_button(
                    "⬇ Download Purchase Order",
                    data=pdf_bytes,
                    file_name=f"{end_company}_{st.session_state.po_number.replace('/', '_')}.pdf",
                    mime="application/pdf",
                    use_container_width=True
                )
                
    # --- Tab 3: Tax Invoice Generator ---
    with tab3:
        # Display company logo instead of text header
        if global_logo_path and os.path.exists(global_logo_path):
            st.image(global_logo_path, width=150)
            st.markdown("### Tax Invoice Generator")
        else:
            st.header("Tax Invoice Generator")  
        
        today = datetime.date.today()
        current_quarter = get_current_quarter()
        
        # Invoice Settings in sidebar for this tab
        st.sidebar.header("Invoice Settings")
        
        # Generate invoice number - SIMPLER LOGIC THAT WORKS WITH EXISTING COUNTER
        def get_invoice_number():
            if st.session_state.last_invoice_number:
                try:
                    last_prefix, last_year_range, last_quarter, last_sequence = parse_invoice_number(st.session_state.last_invoice_number)
                    
                    if last_quarter == current_quarter:
                        next_sequence = get_next_sequence_number_invoice(st.session_state.last_invoice_number)
                        return generate_invoice_number(next_sequence)
                    else:
                        return generate_invoice_number(1)
                except:
                    return generate_invoice_number(st.session_state.invoice_seq)
            else:
                return generate_invoice_number(st.session_state.invoice_seq)
        
        # Initialize or update invoice number when quarter changes
        if "current_invoice_quarter" not in st.session_state:
            st.session_state.current_invoice_quarter = current_quarter
            st.session_state.invoice_number = get_invoice_number()
        
        # Update invoice number if quarter changes
        if st.session_state.get('current_invoice_quarter', '') != current_quarter:
            st.session_state.current_invoice_quarter = current_quarter
            st.session_state.invoice_number = get_invoice_number()
        
        # Display current quarter info
        st.sidebar.info(f"**Current Quarter:** {current_quarter}")
        
        # Show auto-generated breakdown
        try:
            prefix, year_range, quarter, sequence = parse_invoice_number(st.session_state.invoice_number)
            st.sidebar.success(f"**Auto-generated Invoice Number**")
            st.sidebar.info(f"**Format:** {year_range}/{quarter}/{sequence}")
        except:
            st.sidebar.warning("Could not parse invoice number")
        
        # Editable invoice number - SIMPLER VERSION
        st.sidebar.subheader("Invoice Number Editor")
        
        # Parse current invoice number for editing
        try:
            current_prefix, current_year_range, current_q, current_seq = parse_invoice_number(st.session_state.invoice_number)
            
            # Create editable components
            col1, col2, col3 = st.sidebar.columns([2, 2, 1])
            
            with col1:
                new_year_range = st.text_input("Year Range", value=current_year_range, key="invoice_year_edit")
            
            with col2:
                new_quarter = st.text_input("Quarter", value=current_q, key="invoice_quarter_edit")
            
            with col3:
                new_sequence = st.number_input("Sequence", 
                                            min_value=1, 
                                            value=int(current_seq), 
                                            step=1,
                                            key="invoice_seq_edit")
            
            # Construct new invoice number
            new_invoice_number = f"CMI/{new_year_range}/{new_quarter}/{new_sequence:02d}"
            
            # Update if changed
            if new_invoice_number != st.session_state.invoice_number:
                st.session_state.invoice_number = new_invoice_number
                
        except Exception as e:
            st.sidebar.error(f"Error parsing invoice number: {e}")
            st.session_state.invoice_number = generate_invoice_number(st.session_state.invoice_seq)
        
        # Display final invoice number
        st.sidebar.code(st.session_state.invoice_number)
        
        invoice_auto_increment = st.sidebar.checkbox("Auto-increment Sequence", value=True, key="invoice_auto_increment")
        
        if st.sidebar.button("Reset to Auto-generate", use_container_width=True, key="invoice_reset_auto_generate"):
            # DON'T reset the counter file - just use the next sequence
            next_sequence = get_next_invoice_sequence()
            st.session_state.invoice_seq = next_sequence
            st.session_state.last_invoice_number = ""
            st.session_state.invoice_number = generate_invoice_number(next_sequence)
            st.sidebar.success(f"Invoice number reset to next sequence: {next_sequence}")
            st.rerun()

        # Rest of your invoice tab code remains the same...
        col1, col2 = st.columns([1,1])
        with col1:
            st.subheader("Invoice Details")
            
            # Show the current invoice number prominently with sales person info
            st.info(f"**Invoice Number:** {st.session_state.invoice_number}")
            # st.info(f"**Sales Person:** {current_sales_person_info['name']} ({invoice_sales_person}) - {current_sales_person_info['email']}")
            
            # Use the session state invoice number
            invoice_no = st.text_input("Invoice No", st.session_state.invoice_number, key="invoice_number_input")
            # Rest of your code...
            invoice_date = st.text_input("Invoice Date", datetime.date.today().strftime("%d-%m-%Y"))
            Suppliers_Reference = st.text_input("Supplier's Reference", "NA")
            Others_Reference = st.text_input("Other's Reference", "NA")
            buyers_order_no = st.text_input("Buyer's Order No.", "Online")
            buyers_order_date = st.text_input("Buyer's Order Date", datetime.date.today().strftime("%d-%m-%Y"))
            dispatched_through = st.text_input("Dispatched Through", "Online")
            
            # Payment Terms
            payment_terms = st.text_input("Mode/Terms of Payment", "100% Advance with Purchase")
            
            terms_of_delivery = st.text_input("Terms of delivery", "Within Month")
            
            # Destination
            destination = st.text_input("Destination", "Vadodara")
            
            st.subheader("Seller Details")
            vendor_name = st.text_input("Seller Name", "CM INFOTECH")
            vendor_address = st.text_area("Seller Address", "E/402, Ganesh Glory 11, Near BSNL Office, Jagatpur, Chenpur Road, Jagatpur Village, Ahmedabad - 382481")
            vendor_gst = st.text_input("Seller GST No.", "24ANMPP4891R1ZX")
            vendor_msme = st.text_input("Seller MSME Registration No.", "UDYAM-GJ-01-0117646")

        with col2:
            st.subheader("Buyer Details")
            
            # SIMPLE DROPDOWN LIKE QUOTATION TAB
            # Track selection changes for Invoice Buyer
            if 'prev_buyer_invoice' not in st.session_state:
                st.session_state.prev_buyer_invoice = "Select End User"
            if 'prev_buyer_contact_invoice' not in st.session_state:
                st.session_state.prev_buyer_contact_invoice = ""

            selected_enduser_invoice = st.selectbox(
                "Select Buyer", 
                options=get_enduser_dropdown_options(),
                key="enduser_dropdown_invoice"
            )
            
            # UPDATE BUYER FIELDS WHEN DROPDOWN SELECTION CHANGES - WITH CONTACT DROPDOWN
            buyer_changed = selected_enduser_invoice != st.session_state.prev_buyer_invoice
            if buyer_changed:
                st.session_state.prev_buyer_invoice = selected_enduser_invoice
                st.session_state.prev_buyer_contact_invoice = ""
                
            enduser_data = END_USER_DATABASE.get(selected_enduser_invoice, {}) if selected_enduser_invoice != "Select End User" else {}
            contacts = get_contacts_list(enduser_data)
            contact_names = get_contact_dropdown_options(contacts)
            
            # Contact person dropdown for invoice buyer
            selected_buyer_contact = st.selectbox(
                "Select Buyer Contact",
                options=contact_names,
                key="buyer_contact_dropdown_invoice"
            )
            buyer_contact_changed = selected_buyer_contact != st.session_state.prev_buyer_contact_invoice

            if buyer_changed or buyer_contact_changed:
                st.session_state.prev_buyer_contact_invoice = selected_buyer_contact
                contact_idx = contact_names.index(selected_buyer_contact) if selected_buyer_contact in contact_names else 0
                
                if selected_enduser_invoice != "Select End User":
                    st.session_state.invoice_buyer_company = selected_enduser_invoice
                    st.session_state.invoice_buyer_address = enduser_data.get("address", "")
                    st.session_state.invoice_buyer_gst = enduser_data.get("gst_no", "")
                    
                    if contacts and contact_idx < len(contacts):
                        sel_contact = contacts[contact_idx]
                        st.session_state.invoice_buyer_mobile = sel_contact.get("mobile", "")
                        st.session_state.invoice_buyer_email = sel_contact.get("email", "")
                    else:
                        st.session_state.invoice_buyer_mobile = ""
                        st.session_state.invoice_buyer_email = ""
                st.rerun()
            
            # USE SESSION STATE VALUES IN TEXT INPUTS - SIMPLE LIKE QUOTATION
            buyer_name = st.text_input(
                "Buyer Name",
                key="invoice_buyer_company"
            )
            
            buyer_address = st.text_area(
                "Buyer Address",
                key="invoice_buyer_address"
            )

            buyer_mobile = st.text_input(
                "Buyer mobile.",
                key="invoice_buyer_mobile"
            )
            buyer_email = st.text_input(
                "Buyer email.",
                key="invoice_buyer_email"
            )
            buyer_gst = st.text_input(
                "Buyer GST No.",
                key="invoice_buyer_gst"
            )

            st.subheader("Products")
            items = []
            num_items = st.number_input("Number of Products", 1, 10, 1, key="invoice_num_items")
            for i in range(num_items):
                with st.expander(f"Product {i+1}", expanded=True):
                    # Product catalog dropdown
                    product_options = ["-- Select from Catalog --"] + list(PRODUCT_CATALOG.keys())
                    selected_inv_product = st.selectbox(
                        f"Select Product {i+1}",
                        options=product_options,
                        key=f"invoice_product_select_{i}"
                    )
                    
                    # Auto-fill product name and rate from catalog
                    default_desc = "Autodesk BIM Collaborate Pro - Single-user\nCLOUD Commercial New Annual Subscription"
                    default_rate = 36500.00
                    
                    if selected_inv_product and selected_inv_product != "-- Select from Catalog --":
                        catalog_entry = PRODUCT_CATALOG.get(selected_inv_product, {})
                        default_desc = selected_inv_product
                        default_rate = catalog_entry.get("basic", 0.0)
                    
                    # Product description (auto-filled from catalog, editable)
                    desc_name = st.text_area(f"Product Description {i+1}", default_desc, key=f"invoice_desc_{i}")
                    
                    # Serial, Contract, End Date fields
                    col_s, col_c, col_e = st.columns(3)
                    with col_s:
                        serial_no = st.text_input(f"Serial #", "", key=f"invoice_serial_{i}", placeholder="e.g. 575-26831580")
                    with col_c:
                        contract_no = st.text_input(f"Contract #", "", key=f"invoice_contract_{i}", placeholder="e.g. 110004988191")
                    with col_e:
                        end_date = st.text_input(f"End Date", "", key=f"invoice_enddate_{i}", placeholder="e.g. 17/04/2026")
                    
                    # Build final description: product name + serial/contract/end date
                    full_desc = desc_name
                    if serial_no:
                        full_desc += f"\nSerial #{serial_no}"
                    if contract_no:
                        full_desc += f"\nContract #{contract_no}"
                    if end_date:
                        full_desc += f"\nEnd Date: {end_date}"
                    
                    hsn = st.text_input(f"HSN/SAC {i+1}", "997331", key=f"invoice_hsn_{i}")
                    qty = st.number_input(f"Quantity {i+1}", 1.00, 100.00, 1.00, key=f"invoice_qty_{i}")
                    rate = st.number_input(f"Unit Rate {i+1}", 0.00, 100000000.00, default_rate, key=f"invoice_rate_{i}")
                    rate = round(rate, 2)
                    items.append({"description": full_desc, "hsn": hsn, "quantity": qty, "unit_rate": rate})

            st.subheader("Declaration")
            declaration = st.text_area("Declaration", "IT IS HEREBY DECLARED THAT THE SOFTWARE HAS ALREADY BEEN DEDUCTED FOR TDS/WITH HOLDING TAX AND BY VIRTUE OF NOTIFICATION NO.: 21/20, SO 1323[E] DT 13/06/2012, YOU ARE EXEMPTED FROM DEDUCTING TDS ON PAYMENT/CREDIT AGAINST THIS INVOICE")
            
            st.subheader("Company Branding")
            st.info("Using global logo and stamp from sidebar settings")
            logo_path = global_logo_path
            stamp_path = global_stamp_path

            if not logo_path:
                st.warning("⚠ No company logo available")
            if not stamp_path:
                st.warning("⚠ No company stamp available")
            
            st.subheader("Invoice Preview & Download")

            if st.button("Generate Invoice", key="generate_invoice_button"):
                # Get the current invoice number from session state (which includes manual edits)
                current_invoice_no = st.session_state.invoice_number
                
                # Parse the manually edited invoice number to get the sequence
                try:
                    prefix, year_range, quarter, sequence = parse_invoice_number(current_invoice_no)
                    manual_sequence = int(sequence)
                    
                    # UPDATE THE COUNTER FILE to match the manual sequence
                    with open(INVOICE_COUNTER_FILE, 'w') as f:
                        f.write(str(manual_sequence))
                    
                    # Update session state to reflect the new sequence
                    st.session_state.invoice_seq = manual_sequence
                    
                    st.success(f"✅ Invoice sequence updated to: {manual_sequence}")
                    
                except Exception as e:
                    st.error(f"Error parsing invoice number: {e}")
                
                # Now use the manually edited invoice number
                invoice_no = current_invoice_no
                
                # Rest of your invoice calculation code...
                # Calculate amounts with proper rounding like in PO generator
                basic_amount = round(sum(item['quantity'] * item['unit_rate'] for item in items), 2)
                sgst = round(basic_amount * 0.09, 2)
                cgst = round(basic_amount * 0.09, 2)
                final_amount_unrounded = basic_amount + sgst + cgst
                
                # ROUND TO WHOLE NUMBER LIKE PO GENERATOR
                final_amount = round(final_amount_unrounded)
                round_off = final_amount - final_amount_unrounded
                
                # Display calculated amounts for verification
                st.info(f"**Calculated Amounts:** Basic: ₹{basic_amount:.2f}, SGST: ₹{sgst:.2f}, CGST: ₹{cgst:.2f}, Final: ₹{final_amount:.2f}")
                if round_off != 0:
                    st.info(f"**Round Off:** ₹{round_off:.2f}")
                
                # Convert to words with proper Indian currency format
                def convert_to_indian_currency(amount):
                    """Convert amount to Indian currency words format"""
                    try:
                        # Split into rupees and paise
                        rupees = int(amount)
                        paise = round((amount - rupees) * 100)
                        
                        rupees_text = num2words(rupees, to='cardinal', lang='en_IN').title()
                        
                        if paise > 0:
                            paise_text = num2words(paise, to='cardinal', lang='en_IN').title()
                            return f"{rupees_text} Rupees And {paise_text} Paise Only/-"
                        else:
                            return f"{rupees_text} Rupees Only/-"
                            
                    except Exception as e:
                        return f"Amount: ₹{amount:.2f}"

                amount_in_words = convert_to_indian_currency(final_amount)
                tax_in_words = convert_to_indian_currency(round(sgst + cgst, 2))

                invoice_data = {
                    "invoice": {"invoice_no": invoice_no, "date": invoice_date},
                    "Reference": {"Suppliers_Reference": Suppliers_Reference, "Other": Others_Reference},
                    "vendor": {"name": vendor_name, "address": vendor_address, "gst": vendor_gst, "msme": vendor_msme},
                    "buyer": {"name": buyer_name, "address": buyer_address, "gst": buyer_gst, "mobile":buyer_mobile, "email":buyer_email},
                    "invoice_details": {
                        "buyers_order_no": buyers_order_no,
                        "buyers_order_date": buyers_order_date,
                        "dispatched_through": dispatched_through,
                        "payment_terms": payment_terms,
                        "terms_of_delivery": terms_of_delivery,
                        "destination": destination
                    },
                    "items": items,
                    "totals": {
                        "basic_amount": basic_amount,
                        "sgst": sgst,
                        "cgst": cgst,
                        "final_amount": final_amount,
                        "amount_in_words": amount_in_words,
                        "tax_in_words": tax_in_words
                    },
                    "declaration": declaration
                }

                pdf_file = create_invoice_pdf(invoice_data, logo_path, stamp_path)

                # Store the last invoice number for sequence tracking
                st.session_state.last_invoice_number = invoice_no
                
                # Auto-increment for next invoice - BUT RESPECT MANUAL SEQUENCE
                if invoice_auto_increment:
                    # Get the next sequence based on the manually set sequence
                    next_sequence = manual_sequence + 1
                    st.session_state.invoice_seq = next_sequence
                    
                    # Update the counter file for next time
                    with open(INVOICE_COUNTER_FILE, 'w') as f:
                        f.write(str(next_sequence))

                st.success("Invoice generated successfully!")
                
                st.download_button(
                    "⬇ Download Invoice PDF",
                    data=pdf_file,
                    file_name=f"{buyer_name}_{invoice_date}_{invoice_no.replace('/', '_')}.pdf",
                    mime="application/pdf",
                    key="invoice_download_button")
                                
# Clean up temporary files
for path in ["github_logo.jpg", "github_stamp.jpg", "custom_logo.jpg", "custom_stamp.jpg"]:
    if os.path.exists(path):
        try:
            os.remove(path)
        except:
            pass

st.divider()
st.caption("© 2025 Document Generator - CM INFOTECH")

if __name__ == "__main__":
    main()




















# import streamlit as st
# from fpdf import FPDF
# import pandas as pd
# from num2words import num2words
# import datetime
# import io
# from PIL import Image
# import os
# from fpdf import FPDF, HTMLMixin
# import textwrap
# import html as _html 
# import json
# import requests  # Add this import for downloading from GitHub

# # GitHub Configuration - FIXED URLs
# LOGO_URL = "https://raw.githubusercontent.com/cmisales26/purchase-order-dashboard/main/logo_final.jpg"
# STAMP_URL = "https://raw.githubusercontent.com/cmisales26/purchase-order-dashboard/main/stamp.jpg"

# import time

# # --- Global Data and Configuration ---
# # Product catalog is now loaded from products.json (same pattern as vendor.json and endusers.json)

# # Load data from JSON files with BETTER CACHE CONTROL
# @st.cache_data(ttl=1)  # Cache for only 1 second - updates immediately
# def load_json_data(filename, default_data=None):
#     """Load data from JSON file with BETTER caching and error handling"""
#     try:
#         # Add timestamp to force cache refresh
#         timestamp = time.time()
        
#         # Get the absolute path to ensure we're reading the right file
#         current_dir = os.path.dirname(os.path.abspath(__file__))
#         file_path = os.path.join(current_dir, filename)
        
#         with open(file_path, 'r', encoding='utf-8') as f:
#             data = json.load(f)
        
#         return data
        
#     except FileNotFoundError:
#         st.sidebar.warning(f"⚠️ {filename} not found. Using empty database.")
#         return default_data or {}
#     except json.JSONDecodeError as e:
#         st.sidebar.error(f"❌ Error reading {filename}: {e}. Using empty database.")
#         return default_data or {}
#     except Exception as e:
#         st.sidebar.error(f"❌ Unexpected error reading {filename}: {e}. Using empty database.")
#         return default_data or {}

# # Load vendor, end user, and product databases
# VENDOR_DATABASE = load_json_data('vendor.json')
# END_USER_DATABASE = load_json_data('endusers.json')
# PRODUCT_CATALOG = load_json_data('products.json')

# # Debug: Print what's loaded
# print("=" * 50)
# print(f"DEBUG: Loaded {len(VENDOR_DATABASE)} vendors from vendor.json")
# print(f"DEBUG: Loaded {len(END_USER_DATABASE)} end users from endusers.json")
# print(f"DEBUG: Loaded {len(PRODUCT_CATALOG)} products from products.json")
# print("=" * 50)

# # Sales Person Mapping - ONLY ONE DEFINITION
# SALES_PERSON_MAPPING = {
#     "CP": {"name": "Chirag Prajapati", "email": "chirag@cminfotech.com", "mobile": "+91 87339 15721","designation": "Founder"},
#     "HP": {"name": "Hiral Patel", "email": "hiral@cminfotech.com", "mobile": "+91 95581 15721","designation": "Inside Sales Executive"},
#     "KP": {"name": "Khushi Patel", "email": "khushi@cminfotech.com", "mobile": "+91 97241 15721","designation": "Inside Sales Executive"},
#     "SD": {"name": "Sakshi Darji", "email": "sakshi@cminfotech.com", "mobile": "+91 74051 15721","designation": "Inside Sales Executive"}
# }

# # --- Helper: Get contacts from a database entry (supports old & new format) ---
# def get_contacts_list(entry_data):
#     """Get contacts array from an entry, handling both old and new formats."""
#     if "contacts" in entry_data:
#         return entry_data["contacts"]
#     # Backward compatibility: old format with single contact/mobile/email
#     contact = entry_data.get("contact", "").strip()
#     mobile = entry_data.get("mobile", "").strip()
#     email = entry_data.get("email", "").strip()
#     if contact or mobile or email:
#         return [{"name": contact, "mobile": mobile, "email": email}]
#     return []

# def get_contact_dropdown_options(contacts_list):
#     """Get contact names for a secondary dropdown."""
#     if not contacts_list:
#         return ["No contacts available"]
#     return [c.get("name", "Unknown") for c in contacts_list]

# # --- Helper Functions for Vendor Management ---
# def get_vendor_dropdown_options():
#     """Get vendor names for dropdown"""
#     try:
#         vendor_count = len(VENDOR_DATABASE)
#         return ["Select Vendor"] + list(VENDOR_DATABASE.keys())
#     except Exception as e:
#         st.sidebar.error(f"Error getting vendor options: {e}")
#         return ["Select Vendor"]

# def update_vendor_fields(selected_vendor, contact_index=0):
#     """Update session state with vendor details when vendor is selected"""
#     if selected_vendor and selected_vendor != "Select Vendor":
#         vendor_data = VENDOR_DATABASE.get(selected_vendor, {})
#         contacts = get_contacts_list(vendor_data)
        
#         st.session_state.po_vendor_name = selected_vendor
#         st.session_state.po_vendor_address = vendor_data.get("address", "")
#         st.session_state.po_gst_no = vendor_data.get("gst_no", "")
#         st.session_state.po_pan_no = vendor_data.get("pan_no", "")
#         st.session_state.po_msme_no = vendor_data.get("msme_no", "")
        
#         # Set contact fields from selected contact
#         if contacts and contact_index < len(contacts):
#             selected_contact = contacts[contact_index]
#             st.session_state.po_vendor_contact = selected_contact.get("name", "")
#             st.session_state.po_vendor_mobile = selected_contact.get("mobile", "")
#         else:
#             st.session_state.po_vendor_contact = ""
#             st.session_state.po_vendor_mobile = ""

# # --- Helper Functions for End User Management ---
# def get_enduser_dropdown_options():
#     """Get end user names for dropdown"""
#     return ["Select End User"] + list(END_USER_DATABASE.keys())

# def update_enduser_fields(selected_enduser, contact_index=0):
#     """Update session state with end user details when end user is selected"""
#     if selected_enduser and selected_enduser != "Select End User":
#         enduser_data = END_USER_DATABASE.get(selected_enduser, {})
#         contacts = get_contacts_list(enduser_data)
        
#         st.session_state.po_end_company = selected_enduser
#         st.session_state.po_end_address = enduser_data.get("address", "")
#         st.session_state.po_end_gst_no = enduser_data.get("gst_no", "")
        
#         # Set contact fields from selected contact
#         if contacts and contact_index < len(contacts):
#             selected_contact = contacts[contact_index]
#             st.session_state.po_end_person = selected_contact.get("name", "")
#             st.session_state.po_end_mobile = selected_contact.get("mobile", "")
#             st.session_state.po_end_email = selected_contact.get("email", "")
#         else:
#             st.session_state.po_end_person = ""
#             st.session_state.po_end_mobile = ""
#             st.session_state.po_end_email = ""


# # --- Helper Functions for Quotation and PO ---
# def get_current_quarter():
#     """Get current quarter (Q1, Q2, Q3, Q4) based on current month"""
#     month = datetime.datetime.now().month
#     if month in [4, 5, 6]:
#         return "Q1"
#     elif month in [7, 8, 9]:
#         return "Q2"
#     elif month in [10, 11, 12]:
#         return "Q3"
#     else:
#         return "Q4"

# import os

# # Simple file-based counter for PO sequence
# PO_COUNTER_FILE = "po_counter.txt"

# def get_next_po_sequence():
#     """Simple file-based PO sequence counter"""
#     try:
#         # Read current number from file
#         if os.path.exists(PO_COUNTER_FILE):
#             with open(PO_COUNTER_FILE, 'r') as f:
#                 current = int(f.read().strip())
#         else:
#             current = 0
#     except:
#         current = 0
    
#     # Increment
#     next_seq = current + 1
    
#     # Save the new number back to file
#     with open(PO_COUNTER_FILE, 'w') as f:
#         f.write(str(next_seq))
    
#     return next_seq

# def get_current_po_sequence():
#     """Get current PO sequence without incrementing"""
#     try:
#         if os.path.exists(PO_COUNTER_FILE):
#             with open(PO_COUNTER_FILE, 'r') as f:
#                 return int(f.read().strip())
#     except:
#         pass
#     return 1


# def parse_po_number(po_number):
#     """Parse PO number to extract components"""
#     try:
#         parts = po_number.split('/')
#         if len(parts) >= 4:
#             prefix = parts[0]  # C
#             sales_person = parts[1]  # CP, SD, HP, KP
#             year = parts[2]  # 2025
#             quarter_sequence = parts[3]  # Q4_001
#             quarter = quarter_sequence.split('_')[0]  # Q4
#             sequence = quarter_sequence.split('_')[1] if '_' in quarter_sequence else "001"  # 001, 002, etc.
#             return prefix, sales_person, year, quarter, sequence
#     except:
#         pass
#     return "CMI", "CP", str(datetime.datetime.now().year), get_current_quarter(), "001"

# def generate_po_number(sales_person, sequence_number):
#     """Generate PO number with current quarter and sequence"""
#     current_date = datetime.datetime.now()
#     quarter = get_current_quarter()
#     year = str(current_date.year)
#     sequence = f"{sequence_number:03d}"
    
#     return f"CMI/{sales_person}/{year}/{quarter}_{sequence}"

# def get_next_sequence_number_po(po_number):
#     """Extract and increment sequence number from PO number"""
#     try:
#         parts = po_number.split('_')
#         if len(parts) > 1:
#             sequence = parts[-1]
#             return int(sequence) + 1
#     except:
#         pass
#     return 1
# import os

# # Simple file-based counter for quotations
# QUOTATION_COUNTER_FILE = "quotation_counter.txt"

# def get_next_quotation_sequence():
#     """Simple file-based sequence counter"""
#     try:
#         # Read current number from file
#         if os.path.exists(QUOTATION_COUNTER_FILE):
#             with open(QUOTATION_COUNTER_FILE, 'r') as f:
#                 current = int(f.read().strip())
#         else:
#             current = 0
#     except:
#         current = 0
    
#     # Increment
#     next_seq = current + 1
    
#     # Save the new number back to file
#     with open(QUOTATION_COUNTER_FILE, 'w') as f:
#         f.write(str(next_seq))
    
#     return next_seq

# def get_current_quotation_sequence():
#     """Get current sequence without incrementing"""
#     try:
#         if os.path.exists(QUOTATION_COUNTER_FILE):
#             with open(QUOTATION_COUNTER_FILE, 'r') as f:
#                 return int(f.read().strip())
#     except:
#         pass
#     return 1


# def parse_quotation_number(quotation_number):
#     """Parse quotation number to extract components"""
#     try:
#         parts = quotation_number.split('/')
#         if len(parts) >= 5:
#             prefix = parts[0]  # CMI
#             sales_person = parts[1]  # SD, CP, HP, KP
#             quarter = parts[2]  # Q1, Q2, Q3, Q4
#             date_part = parts[3]  # DD-MM-YYYY
#             year_range = parts[4].split('_')[0]  # 2025-2026
#             sequence = parts[4].split('_')[1] if '_' in parts[4] else "001"  # 001, 002, etc.
#             return prefix, sales_person, quarter, date_part, year_range, sequence
#     except:
#         pass
#     return "CMI", "SD", get_current_quarter(), datetime.datetime.now().strftime("%d-%m-%Y"), f"{datetime.datetime.now().year}-{datetime.datetime.now().year+1}", "001"

# def generate_quotation_number(sales_person, sequence_number):
#     """Generate quotation number with current quarter and sequence"""
#     current_date = datetime.datetime.now()
#     quarter = get_current_quarter()
#     year_range = f"{current_date.year}-{current_date.year+1}"
#     sequence = f"{sequence_number:03d}"
    
#     return f"CMI/{sales_person}/{quarter}/{current_date.strftime('%d-%m-%Y')}/{year_range}_{sequence}"

# # --- Add this function with other helper functions ---
# def calculate_quotation_totals(products):
#     """Calculate quotation totals with round-off like PO generator"""
#     products_total = 0
#     for p in products:
#         gst_amt = p["basic"] * p["gst_percent"] / 100
#         per_unit_price = p["basic"] + gst_amt
#         total = per_unit_price * p["qty"]
#         products_total += total

#     # Calculate round off to make final amount whole number (like PO)
#     rounded_total = round(products_total)
#     round_off = rounded_total - products_total
    
#     return {
#         "total_base": sum(p["basic"] * p["qty"] for p in products),
#         "total_gst": sum(p["basic"] * p["gst_percent"] / 100 * p["qty"] for p in products),
#         "grand_total_unrounded": products_total,
#         "grand_total": rounded_total,
#         "round_off": round_off
#     }

# def get_next_sequence_number(quotation_number):
#     """Extract and increment sequence number from quotation number"""
#     try:
#         parts = quotation_number.split('_')
#         if len(parts) > 1:
#             sequence = parts[-1]
#             return int(sequence) + 1
#     except:
#         pass
#     return 1


# import os

# # Simple file-based counter for Invoice sequence
# INVOICE_COUNTER_FILE = "invoice_counter.txt"

# def get_next_invoice_sequence():
#     """Simple file-based Invoice sequence counter"""
#     try:
#         # Read current number from file
#         if os.path.exists(INVOICE_COUNTER_FILE):
#             with open(INVOICE_COUNTER_FILE, 'r') as f:
#                 current = int(f.read().strip())
#         else:
#             current = 0
#     except:
#         current = 0
    
#     # Increment
#     next_seq = current + 1
    
#     # Save the new number back to file
#     with open(INVOICE_COUNTER_FILE, 'w') as f:
#         f.write(str(next_seq))
    
#     return next_seq

# def get_current_invoice_sequence():
#     """Get current Invoice sequence without incrementing"""
#     try:
#         if os.path.exists(INVOICE_COUNTER_FILE):
#             with open(INVOICE_COUNTER_FILE, 'r') as f:
#                 return int(f.read().strip())
#     except:
#         pass
#     return 1



# # --- Helper Functions for Invoice ---
# # --- Helper Functions for Invoice ---
# def parse_invoice_number(invoice_number):
#     """Parse invoice number to extract components - COMPATIBLE WITH EXISTING FORMAT"""
#     try:
#         parts = invoice_number.split('/')
#         if len(parts) >= 4:
#             prefix = parts[0]  # CMI
#             year_range = parts[1]  # 25-26
#             quarter = parts[2]  # Q3
#             sequence = parts[3]  # 01, 02, etc.
#             return prefix, year_range, quarter, sequence
#     except:
#         pass
#     return "CMI", f"{str(datetime.datetime.now().year)[2:]}-{str(datetime.datetime.now().year + 1)[2:]}", get_current_quarter(), "01"

# def generate_invoice_number(sequence_number):
#     """Generate invoice number - KEEP EXISTING FORMAT"""
#     current_date = datetime.datetime.now()
#     quarter = get_current_quarter()
#     year_range = f"{str(current_date.year)[2:]}-{str(current_date.year + 1)[2:]}"
#     sequence = f"{sequence_number:02d}"
    
#     return f"CMI/{year_range}/{quarter}/{sequence}"

# def get_next_sequence_number_invoice(invoice_number):
#     """Extract and increment sequence number from invoice number"""
#     try:
#         parts = invoice_number.split('/')
#         if len(parts) >= 4:
#             sequence = parts[3]
#             return int(sequence) + 1
#     except:
#         pass
#     return get_next_invoice_sequence()  # Use your existing counter

# # --- PDF Class for Two-Page Quotation (Matching Demo Format) ---
# class QUOTATION_PDF(FPDF):
#     def __init__(self, quotation_number="Q-N/A", quotation_date="Date N/A", sales_person_code="CP"):
#         super().__init__()
#         self.set_auto_page_break(auto=True, margin=15)
#         self.set_left_margin(15)
#         self.set_right_margin(15)
#         self.quotation_number = quotation_number
#         self.quotation_date = quotation_date
#         self.sales_person_code = sales_person_code
#         font_dir = os.path.join(os.path.dirname(__file__), "fonts")
#         try:
#             self.add_font("Calibri", "", os.path.join(font_dir, "calibri.ttf"), uni=True)
#             self.add_font("Calibri", "B", os.path.join(font_dir, "calibrib.ttf"), uni=True)
#             self.add_font("Calibri", "I", os.path.join(font_dir, "calibrii.ttf"), uni=True)
#             self.add_font("Calibri", "BI", os.path.join(font_dir, "calibriz.ttf"), uni=True)
#             self.default_font = "Calibri"
#         except:
#             self.default_font = "Helvetica"
        
#     def sanitize_text(self, text):
#         try:
#             return text.encode('latin-1', 'ignore').decode('latin-1')
#         except:
#             return text

#     def header(self):
#         # Logo placement (top right) - FIXED
#         if hasattr(self, 'logo_path') and self.logo_path and os.path.exists(self.logo_path):
#             try:
#                 self.image(self.logo_path, x=155, y=8, w=50)
#             except:
#                 # If image fails, show placeholder
#                 self.set_font(self.default_font, "B", 10)
#                 self.set_xy(150, 8)
#                 self.cell(40, 5, "[LOGO]", border=0, align="C")
            
#         # Main Title (Centered)
#         self.set_font(self.default_font, "B", 16)
#         self.set_y(15)
#         self.ln(5)

#     def footer(self):
#         # Position from bottom (same as invoice)
#         self.set_y(-12)
        
#         # Horizontal line
#         # self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
#         # self.ln(2)
        
#         # Footer content - Computer generated text
#         # self.set_font("Helvetica", "I", 10)
#         # self.cell(0, 4, "This is a Computer Generated Quotation", ln=True, align="C")
        
#         # Company address
#         self.set_font("Helvetica", "", 10)
#         self.cell(0, 4, "E/402, Ganesh Glory 11, Near BSNL Office, Jagatpur - Chenpur Road, Jagatpur Village, Ahmedabad - 382481", ln=True, align="C")
        
#         # Clickable contact info (same as invoice)
#         self.set_font("Helvetica", "U", 10)
#         self.set_text_color(0, 0, 255)  # Blue for links
        
#         email1 = "info@cminfotech.com"
#         phone_number = "+91 873 391 5721"
#         website = "www.cminfotech.com"
        
#         # Center the contact information
#         contact_text = f"{email1} | {phone_number} | {website}"
#         contact_width = self.get_string_width(contact_text)
#         x_contact = (self.w - contact_width) / 2
        
#         self.set_x(x_contact)
#         self.cell(self.get_string_width(email1), 4, email1, link=f"mailto:{email1}")
#         self.set_x(x_contact + self.get_string_width(email1) + self.get_string_width(" | "))
#         self.cell(self.get_string_width(phone_number), 4, phone_number, link=f"tel:{phone_number}")
#         self.set_x(x_contact + self.get_string_width(email1) + self.get_string_width(" | ") + self.get_string_width(phone_number) + self.get_string_width(" | "))
#         self.cell(self.get_string_width(website), 4, website, link="https://www.cminfotech.com/")
        
#         self.set_text_color(0, 0, 0)

#     # def footer(self):
#     #     self.set_y(-18)
#     #     self.set_font(self.default_font, "", 10)
#     #     self.cell(0, 4, "E/402, Ganesh Glory 11, Near BSNL Office, Jagatpur - Chenpur Road, Jagatpur Village, Ahmedabad - 382481", ln=True, align="C")
        
#     #     # Make footer emails and phone clickable - FIXED OVERLAP
#     #     self.set_text_color(0, 0, 255)  # Blue color for links
        
#     #     # Website link
#     #     # self.cell(0, 4, "www.cminfotech.com", ln=True, align="C", link="https://www.cminfotech.com/")
        
#     #     # Email and phone on same line - FIXED
#     #     self.set_font(self.default_font, "U", 10)
#     #     email_text = " info@cminfotech.com "
#     #     phone_text = " +91 873 391 5721"
        
#     #     # Calculate positions for proper alignment
#     #     page_width = self.w - 2 * self.l_margin
#     #     email_width = self.get_string_width(email_text)
#     #     phone_width = self.get_string_width(phone_text)
#     #     separator_width = self.get_string_width(" | ")
        
#     #     total_width = email_width + separator_width + phone_width
#     #     start_x = (page_width - total_width) / 2 + self.l_margin
        
#     #     self.set_x(start_x)
#     #     self.cell(email_width, 4, email_text, ln=0, link=f"mailto:{email_text}")
#     #     self.cell(separator_width, 4, " | ", ln=0)
#     #     self.cell(phone_width, 4, phone_text, ln=True, link=f"tel:{phone_text.replace(' ', '').replace('+', '')}")

#     #     self.cell(0, 4, "www.cminfotech.com", ln=True, align="C", link="https://www.cminfotech.com/")
        
#     #     self.set_text_color(0, 0, 0)  # Reset to black

# def add_clickable_email(pdf, email, label="Email: "):
#     """Add clickable email with label - FIXED OVERLAP"""
#     pdf.set_font(pdf.default_font, "B", 12)
#     label_width = pdf.get_string_width(label)
#     pdf.cell(label_width, 4, label, ln=0)
    
#     pdf.set_text_color(0, 0, 255)  # Blue for clickable
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.cell(0, 4, email, ln=True, link=f"mailto:{email}")
#     pdf.set_text_color(0, 0, 0)  # Reset to black

# def add_clickable_phone(pdf, phone, label="Mobile: "):
#     """Add clickable phone number with label - FIXED OVERLAP"""
#     pdf.set_font(pdf.default_font, "B", 12)
#     label_width = pdf.get_string_width(label)
#     pdf.cell(label_width, 4, label, ln=0)
    
#     pdf.set_text_color(0, 0, 255)  # Blue for clickable
#     pdf.set_font(pdf.default_font, "", 12)
#     # Remove spaces and + for tel link
#     tel_number = phone.replace(' ', '').replace('+', '')
#     pdf.cell(0, 4, phone, ln=True, link=f"tel:{tel_number}")
#     pdf.set_text_color(0, 0, 0)  # Reset to black

# def add_page_one_intro(pdf, data):
#     # Reference Number & Date (Top Right)
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.set_y(35)
#     pdf.cell(0, 5, f"REF NO.: {data['quotation_number']}", ln=True, align="L")
#     pdf.cell(0, 5, f"Date: {data['quotation_date']}", ln=True, align="L")
#     pdf.ln(5)

#     # Recipient Details
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.cell(0, 5, "To,", ln=True)
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.cell(0, 6, pdf.sanitize_text(data['vendor_name']), ln=True)
#     pdf.set_font(pdf.default_font, "", 12)
    
#     # Address handling
#     pdf.multi_cell(94, 4, pdf.sanitize_text(data['vendor_address']))
    
#     pdf.ln(3)
    
#     # Clickable Email
#     if data.get('vendor_email'):
#         add_clickable_email(pdf, data['vendor_email'])
        
#     pdf.ln(1)
#     # Clickable Mobile
#     if data.get('vendor_mobile'):
#         add_clickable_phone(pdf, data['vendor_mobile'])
    
#     pdf.set_font(pdf.default_font, "BU", 12)
#     pdf.cell(0, 5, f"Kind Attention :- {pdf.sanitize_text(data['vendor_contact'])}", align="C", ln=True)
#     pdf.ln(5)

#     # Subject Line
#     pdf.set_font(pdf.default_font, "BU", 12)
#     pdf.cell(0, 6, f"Subject :- {pdf.sanitize_text(data['subject'])}", ln=True)
#     pdf.ln(8)  # Increased spacing

#     # Write the user's custom intro paragraph
#     intro_text = pdf.sanitize_text(data.get("intro_paragraph", ""))
#     if intro_text:
#         write_simple_justified_paragraph(pdf, intro_text)

#     # Fixed company introduction paragraphs - USE THE SIMPLE VERSION
#     fixed_paragraphs = [
#         "Enclosed please find our Quotation for your information and necessary action. You're electing CM Infotech's proposal; your company is assured of our pledge to provide immediate and long-term operational advantages.",
        
#         "CMI (CM INFOTECH) is now one of the leading IT solution providers in India, serving more than 1,000 subscribers across the India in Architecture, Construction, Geospatial, Infrastructure, Manufacturing, Multimedia and Graphic Solutions.",
        
#         "Our partnership with Autodesk, GstarCAD, CADMATE, BricsCAD, ZWCAD, Etabs, Trimble, Bentley, Solidworks, Solid Edge, Bluebeam, Adobe, Microsoft, Corel, Chaos, Nitro, Tally Quick Heal and many more brings in India the best solutions for design, construction and manufacturing. We are committed to making each of our clients successful with their design technology.",
        
#         "As one of our privileged customers, we look forward to having you take part in our journey as we keep our eye on the future, where we will unleash ideas to create a better world!"
#     ]

#     for paragraph in fixed_paragraphs:
#         write_simple_justified_paragraph(pdf, paragraph)
#         pdf.ln(3)  # Add space between paragraphs

#     # Contact Information - MAKE SURE WE HAVE ENOUGH SPACE
#     # Check if we need a new page
#     if pdf.get_y() > 220:  # If we're too low on the page
#         pdf.add_page()
    
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.set_text_color(0, 0, 0)

#     # Normal text - make sure it's complete
#     contact_text = "Please revert back to us, if you need any clarification / information at the below mentioned address or email at "
#     pdf.write(5, contact_text)

#     # Get sales person info dynamically
#     sales_person_code = data.get('sales_person_code', 'SD')
#     sales_person_info = SALES_PERSON_MAPPING.get(sales_person_code, SALES_PERSON_MAPPING['SD'])
    
#     # Email clickable - DYNAMIC from sales person
#     pdf.set_text_color(0, 0, 255)
#     pdf.set_font(pdf.default_font, "U", 12)
#     pdf.write(5, sales_person_info["email"], link=f"mailto:{sales_person_info['email']}")

#     # Back to normal for separator + Mobile:
#     pdf.set_text_color(0, 0, 0)
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.write(5, "  Mobile: ")

#     # Mobile clickable - DYNAMIC from sales person
#     pdf.set_text_color(0, 0, 255)
#     pdf.set_font(pdf.default_font, "U", 12)
#     pdf.write(5, sales_person_info["mobile"], link=f"tel:{sales_person_info['mobile'].replace(' ', '').replace('+', '')}")

#     pdf.ln(10)  # Add space after contact info
#     pdf.set_text_color(0, 0, 0)
#     # Continue with the rest of your contact information...
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.cell(0, 4, "For more information, please visit our web site & Social Media :-", ln=True)
#     pdf.set_font(pdf.default_font, "", 12)
    
#     # Clickable website - RIGHT ALIGNED
#     pdf.set_font(pdf.default_font, "U", 12)
#     pdf.set_text_color(0, 0, 255)

#     # Calculate the width needed for the longest link
#     links = [
#         "https://www.cminfotech.com/",
#         "https://www.linkedin.com/", 
#         "https://wa.me/918733915721",
#         "https://www.facebook.com/",
#         "https://www.instagram.com/"
#     ]

#     # Get the maximum width
#     max_link_width = max(pdf.get_string_width(link) for link in links)

#     # Set right margin position
#     right_margin = pdf.w - pdf.r_margin

#     # Print each link aligned to the right
#     for link in links:
#         # Calculate x position to right-align
#         x_position = right_margin - max_link_width
#         pdf.set_x(x_position)
#         pdf.cell(max_link_width, 4, link, ln=True, link=link)

#     pdf.set_text_color(0, 0, 0)

# def write_simple_justified_paragraph(pdf, text):
#     """Ultra-simple justified paragraphs using multi_cell"""
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.set_text_color(0, 0, 0)
    
#     paragraphs = text.split('\n')
    
#     for paragraph in paragraphs:
#         paragraph = paragraph.strip()
#         if paragraph:
#             # Use multi_cell with justification
#             pdf.multi_cell(0, 5, paragraph, align='J')
#             pdf.ln(3)

# def add_quotation_header(pdf, annexure_text, quotation_text):
#     """Add dynamic quotation header with both annexure and title"""
#     pdf.set_font(pdf.default_font, "BU", 14)
#     pdf.cell(0, 8, annexure_text, ln=True, align="C")
#     pdf.set_font(pdf.default_font, "BU", 12)
#     pdf.cell(0, 6, quotation_text, ln=True, align="C")
#     pdf.ln(8)

# def add_page_two_commercials(pdf, data):
#     pdf.add_page()
#     pdf.ln(10)
#     # Use dynamic header function
#     annexure_text = data.get('annexure_text', 'Annexure I - Commercials')
#     quotation_title = data.get('quotation_title', 'Quotation for Adobe Software')
    
#     add_quotation_header(pdf, annexure_text, quotation_title)

#     # --- Products Table - FIXED COLUMN WIDTHS (Wider Description) ---
#     col_widths = [70, 25, 25, 25, 15, 25]  # Increased Description from 70 to 100
#     headers = ["Description", "Basic Price", "GST Tax @ 18%", "Per Unit Price", "Qty.", "Total"]
    
#     # Table Header
#     pdf.set_fill_color(220, 220, 220)
#     pdf.set_font(pdf.default_font, "B", 10)
#     for width, header in zip(col_widths, headers):
#         pdf.cell(width, 6, header, border=1, align="C", fill=True)
#     pdf.ln()
    
#     # Table Rows
#     pdf.set_font(pdf.default_font, "", 12)
#     grand_total_unrounded = 0.0
    
#     for product in data["products"]:
#         basic_price = product["basic"]
#         qty = product["qty"]
#         gst_amount = basic_price * (product.get("gst_percent", 18.0) / 100)
#         per_unit_price = basic_price + gst_amount
#         total = per_unit_price * qty
#         grand_total_unrounded += total
        
#         # Get current position
#         start_y = pdf.get_y()
        
#         # Description cell (with proper text wrapping)
#         desc = product["name"]
#         pdf.set_font(pdf.default_font, "", 10)
        
#         # Calculate how many lines the description will take
#         desc_lines = pdf.multi_cell(col_widths[0], 5, desc, border=0, split_only=True)
#         desc_height = len(desc_lines) * 6
        
#         # Set position for description
#         pdf.set_xy(pdf.l_margin, start_y)
        
#         # Draw description cell with proper height
#         if len(desc_lines) > 1:
#             # Multi-line description
#             pdf.multi_cell(col_widths[0], 6, desc, border=1)
#             current_y = pdf.get_y()
            
#             # Set positions for other cells WITH COMMA FORMATTING
#             pdf.set_xy(pdf.l_margin + col_widths[0], start_y)
#             pdf.cell(col_widths[1], desc_height, f"{basic_price:,.2f}", border=1, align="R")
#             pdf.cell(col_widths[2], desc_height, f"{gst_amount:,.2f}", border=1, align="R")
#             pdf.cell(col_widths[3], desc_height, f"{per_unit_price:,.2f}", border=1, align="R")
#             pdf.cell(col_widths[4], desc_height, f"{qty:.0f}", border=1, align="C")
#             pdf.cell(col_widths[5], desc_height, f"{total:,.2f}", border=1, align="R")
            
#             # Move to next row
#             pdf.set_y(current_y)
#         else:
#             # Single line description WITH COMMA FORMATTING
#             pdf.cell(col_widths[0], 6, desc, border=1)
#             pdf.cell(col_widths[1], 6, f"{basic_price:,.2f}", border=1, align="R")
#             pdf.cell(col_widths[2], 6, f"{gst_amount:,.2f}", border=1, align="R")
#             pdf.cell(col_widths[3], 6, f"{per_unit_price:,.2f}", border=1, align="R")
#             pdf.cell(col_widths[4], 6, f"{qty:.0f}", border=1, align="C")
#             pdf.cell(col_widths[5], 6, f"{total:,.2f}", border=1, align="R")
#             pdf.ln()

#     # Round Off Row (NEW - like PO) WITH COMMA FORMATTING
#     round_off = data.get('round_off', 0.0)
#     pdf.set_font(pdf.default_font, "B", 10)
#     pdf.cell(sum(col_widths[:-1]), 7, "Round Off", border=1, align="R")
#     pdf.cell(col_widths[5], 7, f"{round_off:,.2f}", border=1, align="R")
#     pdf.ln()

#     # Grand Total Row - WITH COMMA FORMATTING
#     grand_total = data.get('grand_total', grand_total_unrounded)
#     pdf.set_font(pdf.default_font, "B", 10)
#     pdf.cell(sum(col_widths[:-1]), 7, "Final Amount to be Paid", border=1, align="R")
#     pdf.cell(col_widths[5], 7, f"{grand_total:,.2f}", border=1, align="R")
#     pdf.ln(15)

#     # --- Enhanced Box for Terms & Conditions and Bank Details ---
#     pdf.set_font(pdf.default_font, "", 9)

#     # Terms & Conditions with ALL terms in bold
#     price_validity = data.get('price_validity', '10 days from Quotation date')
#     terms = [
#         ("1. Above charges are Inclusive of GST.", ""),
#         ("2. Any changes in Govt. duties, Taxes & Forex rate at the time of dispatch shall be applicable.", ""),
#         ("3. TDS should not be deducted at the time of payment as per Govt. NOTIFICATION NO. 21/2012 [F.No.142/10/2012-SO (TPL)] S.O. 1323(E), DATED 13-6-2012.", ""),
#         ("4. ELD licenses are paper licenses that do not contain media.", ""),
#         ("5. An Internet connection is required to access cloud services.", ""),
#         ("6. Training will be charged at extra cost depending on no. of participants.", ""),
#         ("7. Price Validity: ", price_validity),
#         ("8. Payment: ", "100% Advance along with purchase order"),
#         ("9. Delivery period: ", "1-2 Weeks from the date of Purchase Order"),
#         ("10. Support: ","Includes 12 months of technical support and software updates from OEM."),
#         ("11. Installation: ","Online"),
#         ("12. Cheque to be issued on name of: ", '"CM INFOTECH"'),
#         ("13. Order to be placed on: ", "CM INFOTECH \nE/402, Ganesh Glory 11, Near BSNL Office, Jagatpur - Chenpur Road, Jagatpur Village,\nAhmedabad - 382481")
#     ]

#     # Bank Details
#     bank_info = [
#         ("Name", "CM INFOTECH"),
#         ("Account Number", "88130420182"),
#         ("IFSC Code", "IDFB0040335"),
#         ("SWIFT Code", "IDFBINBBMUM"),
#         ("Bank Name", "IDFC FIRST BANK"),
#         ("Branch", "AHMEDABAD - SHYAMAL BRANCH"),
#         ("MSME", "UDYAM-GJ-01-0117646"),
#         ("GSTIN", "24ANMPP4891R1ZX"),
#         ("PAN No", "ANMPP4891R")
#     ]

#     # Box dimensions and styling
#     x_start = pdf.get_x()
#     y_start = pdf.get_y()
#     page_width = pdf.w - 1.6 * pdf.l_margin
#     col1_width = page_width * 0.62  # 60% for Terms
#     col2_width = page_width * 0.38  # 40% for Bank Details
#     padding = 2.5
#     line_height = 4
#     section_spacing = 2

#     # Calculate required height for both columns
#     def calculate_column_height(items, col_width):
#         height = 0
#         for label, value in items:
#             if value:  # If there's a value part
#                 text = f"{label}{value}"
#             else:
#                 text = label
#             lines = pdf.multi_cell(col_width - 2*padding, line_height, text, split_only=True)
#             height += len(lines) * line_height + section_spacing
#         return height + 3*padding  # Add padding

#     terms_height = calculate_column_height(terms, col1_width)

#     # Calculate bank details height WITHOUT signature section
#     bank_items_height = calculate_column_height(bank_info, col2_width)
#     signature_height = 35  # Estimated height for signature section
    
#     # Use the maximum height between terms and bank items + signature
#     box_height = max(terms_height, bank_items_height + signature_height)

#     # Draw the main box
#     pdf.rect(x_start, y_start, page_width, box_height)

#     # Draw vertical separator line
#     pdf.line(x_start + col1_width, y_start, x_start + col1_width, y_start + box_height)

#     # Add section headers
#     pdf.set_font(pdf.default_font, "B", 12)

#     # Terms & Conditions header
#     pdf.set_xy(x_start + padding, y_start + padding)
#     pdf.cell(col1_width - 2*padding, 5, "Terms & Conditions:", ln=True)

#     # Terms content - INSIDE THE BOX
#     terms_y = pdf.get_y()
#     for i, (label, value) in enumerate(terms):
#         pdf.set_xy(x_start + padding, terms_y)
        
#         if i < 6:  # First 6 terms - ALL BOLD
#             pdf.set_font(pdf.default_font, "B", 10)
#             pdf.multi_cell(col1_width - 2*padding, line_height, label)
            
#         elif value:  # Terms 7-13 with mixed formatting (label + bold value)
#             # Write the regular font part
#             pdf.set_font(pdf.default_font, "", 10)
#             pdf.cell(pdf.get_string_width(label), line_height, label, ln=0)
            
#             # Write the bold part
#             pdf.set_font(pdf.default_font, "B", 10)
#             remaining_width = col1_width - 2*padding - pdf.get_string_width(label)
#             pdf.multi_cell(remaining_width, line_height, value)
            
#             # Reset to regular font
#             pdf.set_font(pdf.default_font, "", 10)
#         else:
#             # Regular terms without special formatting
#             pdf.multi_cell(col1_width - 2*padding, line_height, label)
        
#         terms_y = pdf.get_y()

#     # Bank Details header - INSIDE THE BOX
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.set_xy(x_start + col1_width + padding, y_start + padding)
#     pdf.cell(col2_width - 2*padding, 5, "Bank Details:", ln=True)
#     pdf.set_font(pdf.default_font, "", 12)  # Set to regular for labels

#     # Bank details content - INSIDE THE BOX
#     bank_y = pdf.get_y()
#     for label, value in bank_info:
#         pdf.set_xy(x_start + col1_width + padding, bank_y)
        
#         # Write label in regular font
#         pdf.set_font(pdf.default_font, "", 10)
#         pdf.cell(pdf.get_string_width(f"{label}: "), line_height, f"{label}: ", ln=0)
        
#         # Write value in BOLD font
#         pdf.set_font(pdf.default_font, "B", 10)
#         remaining_width = col2_width - 2*padding - pdf.get_string_width(f"{label}: ")
#         pdf.multi_cell(remaining_width, line_height, value)
        
#         bank_y = pdf.get_y()

#         # --- Signature Block INSIDE BANK DETAILS BOX - POSITIONED NEAR BOTTOM ---
#         # Calculate position to place signature near bottom of the box
#         signature_start_y = y_start + box_height - signature_height - 15

#         pdf.set_font(pdf.default_font, "B", 10)
#         pdf.set_xy(x_start + col1_width + padding, signature_start_y)
#         pdf.cell(col2_width - 2*padding, 5, "Yours Truly,", ln=True)

#         pdf.set_xy(x_start + col1_width + padding, pdf.get_y())
#         pdf.cell(col2_width - 2*padding, 5, "For CM INFOTECH", ln=True)

#         # --- Signature Block with Dynamic Sales Person ---
#         sales_person_code = data.get('sales_person_code', 'SD')
#         sales_person_info = SALES_PERSON_MAPPING.get(sales_person_code, SALES_PERSON_MAPPING['SD'])

#         # Add stamp between "For CM INFOTECH" and sales person name
#         if data.get('stamp_path') and os.path.exists(data['stamp_path']):
#             try:
#                 # Position stamp centered between "For CM INFOTECH" and sales person name
#                 stamp_y = pdf.get_y() + 2  # Small space after "For CM INFOTECH"
#                 stamp_x = x_start + col1_width + padding  # Center the stamp
#                 pdf.image(data['stamp_path'], x=stamp_x, y=stamp_y, w=20)
#                 # Move cursor down after stamp
#                 pdf.set_y(stamp_y + 20)  # Space for stamp + some padding
#             except:
#                 pdf.set_y(pdf.get_y() + 8)  # If stamp fails, add some space
#         else:
#             pdf.set_y(pdf.get_y() + 8)  # Space if no stamp

#         # Sales person name
#         pdf.set_font(pdf.default_font, "", 9)
#         pdf.set_xy(x_start + col1_width + padding, pdf.get_y())
#         pdf.cell(col2_width - 2*padding, 4, sales_person_info["name"], ln=True)

#         # DYNAMIC DESIGNATION - Shows different designation based on sales person selected
#         pdf.set_xy(x_start + col1_width + padding, pdf.get_y())
#         pdf.cell(col2_width - 2*padding, 4, sales_person_info["designation"], ln=True)  # Changed from hardcoded "Inside Sales Executive"

#         # Clickable email in signature
#         pdf.set_font(pdf.default_font, "", 9)
#         pdf.set_text_color(0, 0, 0)
#         pdf.set_xy(x_start + col1_width + padding, pdf.get_y())
#         label = "Email: "
#         pdf.cell(pdf.get_string_width(label), 4, label, ln=0)
#         pdf.set_font(pdf.default_font, "U", 9)
#         pdf.set_text_color(0, 0, 255)
#         pdf.cell(col2_width - 2*padding - pdf.get_string_width(label), 4, sales_person_info["email"], 
#                 ln=True, link=f"mailto:{sales_person_info['email']}")

#         # Clickable phone in signature
#         pdf.set_text_color(0, 0, 0)
#         pdf.set_font(pdf.default_font, "", 9)
#         pdf.set_xy(x_start + col1_width + padding, pdf.get_y())
#         label = "Mobile: "
#         pdf.cell(pdf.get_string_width(label), 4, label, ln=0)
#         pdf.set_font(pdf.default_font, "U", 9)
#         pdf.set_text_color(0, 0, 255)
#         pdf.cell(col2_width - 2*padding - pdf.get_string_width(label), 4, sales_person_info["mobile"], 
#                 ln=True, link=f"tel:{sales_person_info['mobile'].replace(' ', '').replace('+', '')}")
#         pdf.set_text_color(0, 0, 0)

#     # Move cursor below the box
#     pdf.set_xy(x_start, y_start + box_height + 10)

    
# def create_quotation_pdf(quotation_data, logo_path=None, stamp_path=None):
#     """Orchestrates the creation of the two-page PDF."""
#     sales_person_code = quotation_data.get('sales_person_code', 'SD')
#     pdf = QUOTATION_PDF(quotation_number=quotation_data['quotation_number'], 
#                         quotation_date=quotation_data['quotation_date'],
#                         sales_person_code=sales_person_code)
    
#     # Set logo path for header
#     if logo_path and os.path.exists(logo_path):
#         pdf.logo_path = logo_path
    
#     quotation_data['stamp_path'] = stamp_path

#     pdf.add_page()
    
#     # 1. Add Page 1 (Introduction Letter)
#     add_page_one_intro(pdf, quotation_data)

#     # 2. Add Page 2 (Commercials, Terms, Bank Details)
#     add_page_two_commercials(pdf, quotation_data)
    
#     # Handle PDF output properly
#     try:
#         pdf_output = pdf.output(dest='S')
        
#         if isinstance(pdf_output, str):
#             return pdf_output.encode('latin-1')
#         elif isinstance(pdf_output, bytearray):
#             return bytes(pdf_output)
#         elif isinstance(pdf_output, bytes):
#             return pdf_output
#         else:
#             return str(pdf_output).encode('latin-1')
            
#     except Exception:
#         # Fallback method
#         try:
#             buffer = io.BytesIO()
#             pdf.output(dest=buffer)
#             return buffer.getvalue()
#         except Exception as e:
#             st.error(f"PDF generation failed: {e}")
#             return b""

# from fpdf import FPDF
# # --- PDF Class for Tax Invoice ---
# class PDF(FPDF):
#     def __init__(self):
#         super().__init__()
        
#         font_dir = os.path.join(os.path.dirname(__file__), "fonts")
#         try:
#             self.add_font("Calibri", "", os.path.join(font_dir, "calibri.ttf"), uni=True)
#             self.add_font("Calibri", "B", os.path.join(font_dir, "calibrib.ttf"), uni=True)
#             self.add_font("Calibri", "I", os.path.join(font_dir, "calibrii.ttf"), uni=True)
#             self.add_font("Calibri", "BI", os.path.join(font_dir, "calibriz.ttf"), uni=True)
#             self.default_font = "Calibri"
#         except:
#             self.default_font = "Helvetica"

#         self.set_font(self.default_font, "", 8)
#         self.set_left_margin(10)
#         self.set_right_margin(15)
        
#         # Store logo file path for use in header
#         self.logo_file = None

#     def header(self):
#         # Add logo on every page (including second page)
#         if self.logo_file and self.page_no() >= 1:  # Show logo on all pages
#             try:
#                 self.image(self.logo_file, x=155, y=8, w=50)
#             except Exception as e:
#                 # You can add a warning here if needed, but don't show in header
#                 pass
#         self.ln(9)
#         self.set_font(self.default_font, "B", 15)
#         self.cell(0, 6, "TAX INVOICE", ln=True, align="C")
#         self.ln(1)
        
#     def footer(self):
#         # Position at 1.5 cm from bottom
#         self.set_y(-15)
        
#         # Footer content
#         # self.set_font(self.default_font, "I", 10)
#         # self.cell(0, 4, "SUBJECT TO AHMEDABAD JURISDICTION", ln=True, align="C")

#         self.set_font(self.default_font, "I", 10)
#         self.cell(0, 4, "This is a Computer Generated Invoice", ln=True, align="C")
        
#         self.set_font(self.default_font, "", 10)
#         self.cell(0, 4, "E/402, Ganesh Glory 11, Near BSNL Office, Jagatpur - Chenpur Road, Jagatpur Village, Ahmedabad - 382481", ln=True, align="C")
        
#         # Clickable contact info
#         self.set_font(self.default_font, "U", 10)
#         self.set_text_color(0, 0, 255)
        
#         email1 = "info@cminfotech.com"
#         phone_number = "+91 873 391 5721"
#         website = "www.cminfotech.com"
        
#         # Center the contact information
#         contact_text = f"{email1} | {phone_number} | {website}"
#         contact_width = self.get_string_width(contact_text)
#         x_contact = (self.w - contact_width) / 2
        
#         self.set_x(x_contact)
#         self.cell(self.get_string_width(email1), 4, email1, link=f"mailto:{email1}")
#         self.set_x(x_contact + self.get_string_width(email1) + self.get_string_width(" | "))
#         self.cell(self.get_string_width(phone_number), 4, phone_number, link=f"tel:{phone_number}")
#         self.set_x(x_contact + self.get_string_width(email1) + self.get_string_width(" | ") + self.get_string_width(phone_number) + self.get_string_width(" | "))
#         self.cell(self.get_string_width(website), 4, website, link="https://www.cminfotech.com/")
        
#         self.set_text_color(0, 0, 0)


# # --- Function to Create Invoice PDF ---
# def create_invoice_pdf(invoice_data, logo_file="logo_final.jpg", stamp_file="stamp.jpg"):
#     pdf = PDF()
#     pdf.set_auto_page_break(auto=True, margin=10)
    
#     # Store logo file path in the PDF instance for use in header
#     pdf.logo_file = logo_file
    
#     pdf.add_page()

#     # --- Logo on top right --- (This will now be handled by header() on all pages)
#     # Remove the individual logo placement since it's now in header()

#     # === HEADER (Vendor + Invoice Details) ===
#     pdf.set_font(pdf.default_font, "B", 13)
#     pdf.cell(95, 8, "CM INFOTECH.", border="LRT", ln=0)
#     pdf.cell(48, 8, "Invoice No.", border=1, ln=0, align="L")
#     pdf.cell(48, 8, "Invoice Date", border=1, ln=1, align="L")

#     y_left_start = pdf.get_y()

#     # --- Left Side (Vendor Details) ---
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.multi_cell(95, 4, invoice_data['vendor']['address'], border="L")
    
#     # Vendor details lines
#     vendor_lines = [
#         ("GST No. : ", invoice_data['vendor']['gst']),
#         ("MSME Registration No. : ", invoice_data['vendor']['msme']),
#         ("E-Mail : ", "cm.infotech2014@gmail.com"),
#         ("Mobile No. : ", "8733915721"),
#     ]
    
#     for i, (label, value) in enumerate(vendor_lines):
#         pdf.set_x(10)
#         pdf.set_font(pdf.default_font, "B", 12)
#         label_width = pdf.get_string_width(label) 
#         pdf.cell(label_width, 6, label, border="L", ln=0)
#         pdf.set_font(pdf.default_font, "", 12)
#         border = "R" if i < len(vendor_lines) - 1 else "R"
#         pdf.cell(95 - label_width, 6, value, border=border, ln=1)

#     y_left_end = pdf.get_y()

#     # --- Right Side (Invoice Details) ---
#     pdf.set_xy(105, y_left_start)
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.cell(48, 8, invoice_data['invoice']['invoice_no'], border="LR", ln=0, align="L")
#     pdf.cell(48, 8, invoice_data['invoice']['date'], border="R", ln=1, align="L")

#     # Payment terms - NOW AS INPUT
#     pdf.set_x(105)
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.cell(48, 8, "Mode/Terms of Payment:", border="LRT", ln=0)
#     pdf.set_font(pdf.default_font, "", 12)

#     # Use multi_cell to wrap text to next line - NOW USING INPUT VALUE
#     payment_terms = invoice_data['invoice_details'].get('payment_terms', '100% Advance with Purchase')

#     # Get current Y position before adding the cell
#     y_before = pdf.get_y()

#     # Set position and draw the payment terms cell
#     pdf.set_xy(153, y_before)
#     pdf.multi_cell(48, 4, payment_terms, border="LRT", align="L")

#     # Get Y position after adding the cell
#     y_after = pdf.get_y()

#     # Calculate the actual height of the content
#     actual_height = y_after - y_before

#     # If the actual height is less than 8mm, add an empty cell to make up the difference
#     if actual_height < 8:
#         remaining_height = 8 - actual_height
#         pdf.set_xy(153, y_after)
#         pdf.cell(48, remaining_height, "", border="LR", ln=True)

#     # Supplier's reference
#     pdf.set_x(105)
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.cell(48, 8, "Supplier's Reference:", border="LRT", ln=0)
#     pdf.set_font(pdf.default_font, "", 12)
#     other_ref_value = invoice_data['Reference']['Suppliers_Reference']
#     pdf.cell(48, 8, other_ref_value, border="LRTB", ln=1)

#     # Other's reference
#     pdf.set_x(105)
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.cell(48, 8, "Other's Reference:", border="LRTB", ln=0)
#     pdf.set_font(pdf.default_font, "", 12)
#     other_ref_value = invoice_data['Reference']['Other']
#     pdf.cell(48, 8, other_ref_value, border="LRTB", ln=1)

#     # === BUYER SECTION ===
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.cell(95, 6, "Buyer", border="LT", ln=0)
#     pdf.cell(48, 6, "Buyer's Order No.", border=1, ln=0, align="L")
#     pdf.cell(48, 6, "Buyer's Order Date", border=1, ln=1, align="L")

#     y_buyer_start = pdf.get_y()

#     # --- Buyer Left Details ---
#     y_left_buyer_start = pdf.get_y()
    
#     # Buyer name and address
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.multi_cell(95, 5, invoice_data['buyer']['name'], border="LR")
    
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.multi_cell(95, 4, invoice_data['buyer']['address'], border="LR")
    
#     # Buyer contact details
#     buyer_lines = [
#         ("Email :",invoice_data['buyer']['email']),
#         ("Mobile No :",invoice_data['buyer']['mobile']),
#         ("GST No. :",invoice_data['buyer']['gst']),
#     ]
    
#     for i, (label, value) in enumerate(buyer_lines):
#         pdf.set_x(10)
#         pdf.set_font(pdf.default_font, "B", 12)
#         label_width = pdf.get_string_width(label) + 1
#         pdf.cell(label_width, 6, label, border="L", ln=0)
#         pdf.set_font(pdf.default_font, "", 12)
#         border = "R" if i < len(buyer_lines) - 1 else "R"
#         pdf.cell(95 - label_width, 6, value, border=border, ln=1)

#     y_buyer_left_end = pdf.get_y()
#     total_left_height = y_buyer_left_end - y_left_buyer_start

#     # --- Buyer Right Details ---
#     pdf.set_xy(105, y_buyer_start)
    
#     # Calculate right side cell heights to match left side
#     num_right_rows = 4
#     right_cell_height = total_left_height / num_right_rows
    
#     # Row 1: Buyer's Order No/Date
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.cell(48, right_cell_height, invoice_data['invoice_details']['buyers_order_no'], border="LR", ln=0, align="L")
#     pdf.cell(48, right_cell_height, invoice_data['invoice_details']['buyers_order_date'], border="R", ln=1, align="L")

#     # Row 2: Dispatched Through
#     pdf.set_x(105)
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.cell(48, right_cell_height, "Dispatched Through", border="LRT", ln=0)
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.cell(48, right_cell_height, invoice_data['invoice_details']['dispatched_through'], border="RT", ln=1)

#     # Row 3: Destination
#     pdf.set_x(105)
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.cell(48, right_cell_height, "Destination", border="LRT", ln=0)
#     pdf.set_font(pdf.default_font, "", 12)
#     destination = invoice_data['invoice_details'].get('destination', 'Vadodara')
#     pdf.cell(48, right_cell_height, destination, border="RT", ln=1)

#     # Row 4: Terms of delivery
#     pdf.set_x(105)
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.cell(48, right_cell_height, "Terms of delivery", border="LRT", ln=0)
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.cell(48, right_cell_height, invoice_data['invoice_details']['terms_of_delivery'], border="LRT", ln=1)

#     # Set Y position to continue from the maximum height
#     pdf.set_y(max(y_buyer_left_end, y_buyer_start + total_left_height))
    
#     pdf.ln(0.3)
    
#     # --- Item Table Header ---
#     pdf.set_font(pdf.default_font, "B", 12)
#     col_widths = [13, 82, 22, 23, 23, 28]
    
#     # Header row
#     pdf.cell(col_widths[0], 5, "Sr.No.", border=1, align="C")
#     pdf.cell(col_widths[1], 5, "Description of Goods", border=1, align="C")
#     pdf.cell(col_widths[2], 5, "HSN/SAC", border=1, align="C")
#     pdf.cell(col_widths[3], 5, "Quantity", border=1, align="C")
#     pdf.cell(col_widths[4], 5, "Unit Rate", border=1, align="C")
#     pdf.cell(col_widths[5], 5, "Amount", border=1, ln=True, align="C")

#     # --- Items ---
#     pdf.set_font(pdf.default_font, "", 12)
#     line_height = 5

#     # Store HSN/SAC codes for use in tax summary
#     hsn_codes = []
    
#     for i, item in enumerate(invoice_data["items"], start=1):
#         # Store HSN code for tax summary
#         hsn_codes.append(item['hsn'])
        
#         # Check if we need a new page before adding each item
#         if pdf.get_y() + 25 > pdf.page_break_trigger:
#             pdf.add_page()
#             # Re-add header for new page
#             pdf.set_font(pdf.default_font, "B", 12)
#             pdf.cell(col_widths[0], 5, "Sr. No.", border=1, align="C")
#             pdf.cell(col_widths[1], 5, "Description of Goods", border=1, align="C")
#             pdf.cell(col_widths[2], 5, "HSN/SAC", border=1, align="C")
#             pdf.cell(col_widths[3], 5, "Quantity", border=1, align="C")
#             pdf.cell(col_widths[4], 5, "Unit Rate", border=1, align="C")
#             pdf.cell(col_widths[5], 5, "Amount", border=1, ln=True, align="C")
#             pdf.set_font(pdf.default_font, "", 12)
            
#         x_start = pdf.get_x()
#         y_start = pdf.get_y()

#         # Description cell (multi-line)
#         pdf.set_xy(x_start + col_widths[0], y_start)
#         pdf.multi_cell(col_widths[1], line_height, item['description'], border="LRT", align="L")
#         y_after_desc = pdf.get_y()
        
#         row_height = y_after_desc - y_start
        
#         # Other cells for the row WITH COMMA FORMATTING
#         pdf.set_xy(x_start, y_start)
#         pdf.multi_cell(col_widths[0], row_height, str(i), border="LRT", align="C")
        
#         pdf.set_xy(x_start + col_widths[0] + col_widths[1], y_start)
#         pdf.multi_cell(col_widths[2], row_height, item['hsn'], border="LRT", align="C")
        
#         pdf.set_xy(x_start + sum(col_widths[:3]), y_start)
#         pdf.multi_cell(col_widths[3], row_height, str(item['quantity']), border="LRT", align="C")
        
#         pdf.set_xy(x_start + sum(col_widths[:4]), y_start)
#         pdf.multi_cell(col_widths[4], row_height, f"{item['unit_rate']:,.2f}", border="LRT", align="R")  # Added comma formatting
        
#         amount = item['quantity'] * item['unit_rate']
#         pdf.set_xy(x_start + sum(col_widths[:-1]), y_start)
#         pdf.multi_cell(col_widths[5], row_height, f"{amount:,.2f}", border="LRT", align="R")  # Added comma formatting

#         pdf.set_xy(x_start, y_start + row_height)

#     # --- ADD EMPTY PRODUCT TABLE ROW FOR SPACE ---
#     x_start = pdf.get_x()
#     y_start = pdf.get_y()
    
#     # Create an empty row with the same structure
#     empty_row_height = 15  # Height for the empty space row
    
#     pdf.set_xy(x_start, y_start)
#     pdf.multi_cell(col_widths[0], empty_row_height, "", border="LRB", align="C")
    
#     pdf.set_xy(x_start + col_widths[0], y_start)
#     pdf.multi_cell(col_widths[1], empty_row_height, "", border="LRB", align="C")
    
#     pdf.set_xy(x_start + col_widths[0] + col_widths[1], y_start)
#     pdf.multi_cell(col_widths[2], empty_row_height, "", border="LRB", align="C")
    
#     pdf.set_xy(x_start + sum(col_widths[:3]), y_start)
#     pdf.multi_cell(col_widths[3], empty_row_height, "", border="LRB", align="C")
    
#     pdf.set_xy(x_start + sum(col_widths[:4]), y_start)
#     pdf.multi_cell(col_widths[4], empty_row_height, "", border="LRB", align="C")
    
#     pdf.set_xy(x_start + sum(col_widths[:-1]), y_start)
#     pdf.multi_cell(col_widths[5], empty_row_height, "", border="LRB", align="C")
    
#     pdf.set_xy(x_start, y_start + empty_row_height)

#     # Check if we need a new page before totals
#     if pdf.get_y() + 60 > pdf.page_break_trigger:
#         pdf.add_page()

# # --- Totals WITH COMMA FORMATTING ---
#     pdf.set_font(pdf.default_font, "B", 12)
#     total_width = sum(col_widths[:5])
#     pdf.ln(0.2)
#     pdf.cell(total_width, 5, "Basic Amount", border=1, align="L")
#     pdf.cell(col_widths[5], 5, f"{invoice_data['totals']['basic_amount']:,.2f}", border=1, ln=True, align="R")  # Added comma formatting
    
#     pdf.cell(total_width, 5, "SGST @ 9%", border=1, align="L")
#     pdf.cell(col_widths[5], 5, f"{invoice_data['totals']['sgst']:,.2f}", border=1, ln=True, align="R")  # Added comma formatting
    
#     pdf.cell(total_width, 5, "CGST @ 9%", border=1, align="L")
#     pdf.cell(col_widths[5], 5, f"{invoice_data['totals']['cgst']:,.2f}", border=1, ln=True, align="R")  # Added comma formatting
    
#     # Add Round Off row if needed WITH COMMA FORMATTING
#     round_off = invoice_data['totals']['final_amount'] - (invoice_data['totals']['basic_amount'] + invoice_data['totals']['sgst'] + invoice_data['totals']['cgst'])
#     if round_off != 0:
#         pdf.cell(total_width, 5, "Round Off", border=1, align="L")
#         pdf.cell(col_widths[5], 5, f"{round_off:,.2f}", border=1, ln=True, align="R")  # Added comma formatting

#     pdf.cell(total_width, 5, "Final Amount to be Paid", border=1, align="L")
#     pdf.cell(col_widths[5], 5, f"{invoice_data['totals']['final_amount']:,.2f}", border=1, ln=True, align="R")  # Added comma formatting

    
#     # --- Amount in Words ---
#     # First set the position and draw the border
#     pdf.cell(191, 5, "", border=1, ln=True)

#     # Now go back and write the text with mixed formatting
#     pdf.set_y(pdf.get_y() - 5)  # Move back up to the same line
#     pdf.set_x(10)  # Starting X position

#     # Get the text
#     label = "Amount Chargeable (in words): "
#     amount_text = invoice_data['totals']['amount_in_words']
#     total_text = label + amount_text

#     # Calculate available width
#     available_width = 191 - 4  # Total width minus margins

#     # Try different font sizes to fit on one line
#     fits_on_one_line = False
#     for font_size in [12, 11, 10, 9, 8]:
#         pdf.set_font(pdf.default_font, "B", font_size)
#         label_width = pdf.get_string_width(label)
        
#         pdf.set_font(pdf.default_font, "", font_size)
#         amount_width = pdf.get_string_width(amount_text)
        
#         total_width = label_width + amount_width
        
#         if total_width <= available_width:
#             # This font size works
#             fits_on_one_line = True
            
#             # Write label in bold
#             pdf.set_font(pdf.default_font, "B", font_size)
#             pdf.cell(label_width, 5, label, ln=0)
            
#             # Write amount in normal font
#             pdf.set_font(pdf.default_font, "", font_size)
#             pdf.cell(amount_width, 5, amount_text, ln=True)
#             break

#     # If even size 8 doesn't fit, we need a different approach
#     if not fits_on_one_line:
#         # Use size 8 and let it wrap, but keep as much as possible on same line
#         pdf.set_font(pdf.default_font, "B", 8)
#         label_width = pdf.get_string_width(label)
#         pdf.cell(label_width, 5, label, ln=0)
        
#         pdf.set_font(pdf.default_font, "", 8)
        
#         # Find how much of the amount can fit on the same line
#         words = amount_text.split()
#         first_line = ""
#         remaining_words = []
#         remaining_width = available_width - label_width
        
#         for word in words:
#             test_line = first_line + " " + word if first_line else word
#             if pdf.get_string_width(test_line) <= remaining_width:
#                 first_line = test_line
#             else:
#                 remaining_words = words[words.index(word):]
#                 break
        
#         # Write first part on same line
#         pdf.cell(pdf.get_string_width(first_line), 5, first_line, ln=True)
        
#         # Write remaining on next line
#         if remaining_words:
#             pdf.set_x(10)
#             pdf.multi_cell(191, 4, " ".join(remaining_words), align='L')

#     # Check if we need a new page before tax summary
#     if pdf.get_y() + 60 > pdf.page_break_trigger:
#         pdf.add_page()

#     # --- Tax Summary Table ---
#     pdf.set_font(pdf.default_font, "B", 12)
    
#     # Main header
#     pdf.cell(34, 10, "HSN/SAC", border="LRT", align="C")
#     pdf.cell(34, 10, "Taxable Value", border="LRT", align="C")
#     pdf.cell(60, 5, "Central Tax", border=1, align="C")
#     pdf.cell(63, 5, "State Tax", border=1, ln=True, align="C")

#     # Sub-header
#     pdf.cell(34, 1, "", border="L", ln=False)
#     pdf.cell(34, 1, "", border="L", ln=False)
#     pdf.cell(30, 5, "Rate", border="L", align="C")
#     pdf.cell(30, 5, "Amount", border="LR", align="C")
#     pdf.cell(32, 5, "Rate", border="L", align="C")
#     pdf.cell(31, 5, "Amount", border="LR", ln=True, align="C")

#     pdf.set_font(pdf.default_font, "", 12)
    
#     # Get the HSN code from the first item (assuming all items have same HSN)
#     # If you have multiple HSN codes, you might want to aggregate them differently
#     primary_hsn = hsn_codes[0] if hsn_codes else ""
    
#     hsn_tax_value = sum(item['quantity'] * item['unit_rate'] for item in invoice_data["items"])
#     hsn_sgst = hsn_tax_value * 0.09
#     hsn_cgst = hsn_tax_value * 0.09
    
#     # Data row - using the actual HSN code from products WITH COMMA FORMATTING
#     pdf.cell(34, 5, primary_hsn, border=1, align="C")
#     pdf.cell(34, 5, f"{hsn_tax_value:,.2f}", border=1, align="C")  # Added comma formatting
#     pdf.cell(30, 5, "9%", border=1, align="C")
#     pdf.cell(30, 5, f"{hsn_sgst:,.2f}", border=1, align="C")  # Added comma formatting
#     pdf.cell(32, 5, "9%", border=1, align="C")
#     pdf.cell(31, 5, f"{hsn_cgst:,.2f}", border=1, ln=True, align="C")  # Added comma formatting

#     # Total row WITH COMMA FORMATTING
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.cell(34, 5, "Total", border=1, align="C")
#     pdf.cell(34, 5, f"{hsn_tax_value:,.2f}", border=1, align="C")  # Added comma formatting
#     pdf.cell(30, 5, "", border=1, align="C")
#     pdf.cell(30, 5, f"{hsn_sgst:,.2f}", border=1, align="C")  # Added comma formatting
#     pdf.cell(32, 5, "", border=1, align="C")
#     pdf.cell(31, 5, f"{hsn_cgst:,.2f}", border=1, ln=True, align="C")  # Added comma formatting
    
#     # --- Tax Amount in Words ---
#     # Save current position
#     current_y = pdf.get_y()
#     current_x = pdf.get_x()

#     label_part = "Tax Amount (in words): "
#     value_part = invoice_data['totals']['tax_in_words']

#     # Calculate available width
#     available_width = 195 - 4  # Total width minus margins

#     # Try different font sizes to fit on one line
#     fits_on_one_line = False
#     for font_size in [12, 11, 10, 9, 8]:
#         pdf.set_font(pdf.default_font, "B", font_size)
#         label_width = pdf.get_string_width(label_part)
        
#         pdf.set_font(pdf.default_font, "", font_size)
#         value_width = pdf.get_string_width(value_part)
        
#         total_width = label_width + value_width
        
#         if total_width <= available_width:
#             # This font size works
#             fits_on_one_line = True
            
#             # Write label in bold
#             pdf.set_font(pdf.default_font, "B", font_size)
#             pdf.cell(label_width, 5, label_part, border="LTB", ln=0)
            
#             # Write value in normal font on same line
#             pdf.set_font(pdf.default_font, "", font_size)
#             remaining_width = available_width - label_width
#             pdf.cell(remaining_width, 5, value_part, border="TRB", ln=True)
#             break

#     # If even size 8 doesn't fit
#     if not fits_on_one_line:
#         # Use size 8 and keep as much as possible on same line
#         pdf.set_font(pdf.default_font, "B", 8)
#         label_width = pdf.get_string_width(label_part)
#         pdf.cell(label_width, 5, label_part, border="LTB", ln=0)
        
#         pdf.set_font(pdf.default_font, "", 8)
        
#         # Find how much of the value can fit on the same line
#         words = value_part.split()
#         first_line = ""
#         remaining_words = []
#         remaining_width = available_width - label_width
        
#         for word in words:
#             test_line = first_line + " " + word if first_line else word
#             if pdf.get_string_width(test_line) <= remaining_width:
#                 first_line = test_line
#             else:
#                 remaining_words = words[words.index(word):]
#                 break
        
#         # Write first part on same line
#         pdf.cell(pdf.get_string_width(first_line), 5, first_line, border="TRB", ln=True)
        
#         # Write remaining on next line with proper borders
#         if remaining_words:
#             pdf.set_x(current_x)
#             pdf.multi_cell(189.7, 4, " ".join(remaining_words), border="LRB", align='L')

#     # pdf.set_font(pdf.default_font, "B", 12)
#     # # Write just the label part in bold
#     # label_part = "Declaration: IT IS HEREBY DECLARED THAT THE SOFTWARE HAS ALREADY BEEN DEDUCTED FOR TDS/WITH HOLDING TAX AND BY VIRTUE OF NOTIFICATION NO.: 21/20, SO 1323[E] DT 13/06/2012, YOU ARE EXEMPTED FROM DEDUCTING TDS ON PAYMENT/CREDIT AGAINST THIS INVOICE "
#     # pdf.cell(pdf.get_string_width(label_part), 5, label_part, border="LTB", ln=0)
    

#     # Check if we need a new page before footer content
#     if pdf.get_y() + 80 > pdf.page_break_trigger:
#         pdf.add_page()

#     # --- Bank Details & Declaration (Side by Side) ---
#     pdf.set_font(pdf.default_font, "B", 10)
#     # Declaration on LEFT, Bank Details on RIGHT
#     pdf.cell(95, 5, "Declaration:", ln=0, border=1)  # Left column
#     pdf.cell(96, 5, "Company's Bank Details", ln=1, border=1)  # Right column

#     # Save current Y position
#     y_before = pdf.get_y()
#     x_left = pdf.get_x()

#     # --- Left column (Declaration) ---
#     pdf.set_xy(x_left, y_before)
#     pdf.set_font(pdf.default_font, "", 10)
#     pdf.multi_cell(95, 4, invoice_data['declaration'], border=1)
#     y_after_left = pdf.get_y()

#     # --- Right column (Bank Details) ---
#     # Reset X position for right column
#     pdf.set_xy(x_left + 95, y_before)

#     # Bank details lines
#     bank_lines = [
#         ("Bank Name", "IDFC FIRST BANK"),
#         ("Branch", "AHMEDABAD Shyamal Branch"),
#         ("Account No", "88130420182"),
#         ("IFS Code", "IDFB0040335")
#     ]

#     pdf.set_font(pdf.default_font, "", 10)

#     # Fixed positions for perfect alignment in right column
#     label_start_x = x_left + 95  # Start of right column
#     colon_x = label_start_x + 25  # Fixed position for all colons
#     value_start_x = colon_x + 5   # Fixed position for values (after colon + space)

#     # Draw bank details with perfectly aligned colons
#     current_y = y_before
#     for label, value in bank_lines:
#         # Set position for label
#         pdf.set_xy(label_start_x, current_y)
#         pdf.set_font(pdf.default_font, "B", 10)
#         pdf.cell(25, 5, label, border="L", ln=0)  # Fixed width for labels, left border
        
#         # Set position for colon (same X for all lines)
#         pdf.set_xy(colon_x, current_y)
#         pdf.cell(5, 5, ":", ln=0)  # Just the colon
        
#         # Set position for value
#         pdf.set_xy(value_start_x, current_y)
#         pdf.set_font(pdf.default_font, "", 10)
#         pdf.cell(66, 5, value, border="R", ln=1)  # Add right border to values
        
#         current_y += 5

#     y_after_right = current_y

#     # Set Y to the maximum of both columns
#     max_y = max(y_after_left, y_after_right)
#     pdf.set_y(max_y)

#     # --- Signature Boxes (Side by Side) ---
#     y_signature_start = pdf.get_y()

#     # Left side - Terms box
#     pdf.set_font(pdf.default_font, "B", 10)
#     pdf.cell(95, 6, "Terms:", border="LRTB", ln=0, align="L")

#     # Right side - Our Company Signature box header
#     pdf.cell(96, 6, "For CM INFOTECH.", border="LRT", ln=1, align="C")

#     # Create the boxes with heights
#     left_box_height = 33
#     right_signature_box_height = 33

#     # --- LEFT BOX - TERMS WITH PROPER WRAPPING ---
#     # Draw border for left box
#     pdf.set_xy(10, y_signature_start + 6)
#     pdf.cell(95, left_box_height, "", border="LRB", ln=0)

#     # Terms as separate lines with wrapping
#     terms = [
#         "1. PAYMENT TO BE A/C PAYEE 'CMINFOTECH'.",
#         "2. ALL WARRANTY SUBJECT TO RESPECTIVE PRINCIPAL COMPANY'S POLICY.",
#         "3. GOOD ONCE SOLD WILL NOT BE TAKEN BACK UNDER ANY CIRCUMSTANCES.",
#         "4. INTEREST WILL BE CHARGED @24% PER ANNUM IF PAYMENT IS NOT MADE WITHIN TIME.",
#     ]

#     # Write terms in left box with wrapping
#     text_x = 10  # Slight indent
#     line_height = 3.5
#     box_top_y = y_signature_start + 3
#     max_width = 95  # Maximum width for text (95 - margins)

#     # First, wrap each term to fit within the box
#     wrapped_lines = []
#     for term in terms:
#         words = term.split()
#         current_line = ""
        
#         for word in words:
#             test_line = current_line + " " + word if current_line else word
#             if pdf.get_string_width(test_line) <= max_width:
#                 current_line = test_line
#             else:
#                 if current_line:
#                     wrapped_lines.append(current_line)
#                 current_line = word
        
#         if current_line:
#             wrapped_lines.append(current_line)

#     # Calculate total height needed for all wrapped lines
#     total_text_height = len(wrapped_lines) * line_height

#     # Calculate starting Y to center text vertically
#     text_start_y = box_top_y + (left_box_height - total_text_height) / 2

#     # Draw each wrapped line
#     current_y = text_start_y
#     for line in wrapped_lines:
#         pdf.set_xy(text_x, current_y)
#         pdf.set_font(pdf.default_font, "", 9)
#         pdf.cell(max_width, line_height, line, ln=1, align="L")
#         current_y += line_height
#     current_y += 1
#     # Add signature line at the bottom
#     signature_y = current_y
#     pdf.set_xy(text_x, signature_y)
#     pdf.set_font(pdf.default_font, "B", 9)
#     label = "SIGNATURE:"
#     label_width = pdf.get_string_width(label)
#     pdf.cell(label_width, line_height, label, ln=0, align="L")

#     # Draw signature line
#     x1 = text_x + label_width + 2
#     y1 = signature_y + 3
#     x2 = x1 + (max_width - label_width - 4)
#     pdf.line(x1, y1, x2, y1)

#     current_y += line_height
#     y_after_left_box = box_top_y + left_box_height

#     # Right signature box (Our Company) - FIXED LAYOUT
#     # Draw border first
#     pdf.set_xy(105, y_signature_start + 6)
#     pdf.cell(96, right_signature_box_height, "", border="LRB")

#     # Add stamp if available (at the top)
#     if stamp_file:
#         try:
#             stamp_width = 25
#             stamp_x = 105 + (96 - stamp_width) / 2
#             stamp_y = y_signature_start + 8  # Position near top
#             pdf.image(stamp_file, x=stamp_x, y=stamp_y, w=stamp_width)
            
#             # Adjust text position based on stamp
#             text_start_y = stamp_y + stamp_width + 2
#         except Exception as e:
#             st.warning(f"Could not add stamp: {e}")
#             text_start_y = y_signature_start + 12
#     else:
#         text_start_y = y_signature_start + 12

#     # Company details - properly centered and spaced
#     company_details = [
#         "Authorized Signatory"
#     ]

#     pdf.set_font(pdf.default_font, "B", 10)
#     pdf.set_text_color(0, 0, 0)

#     # Calculate spacing
#     total_details_height = len(company_details) * 5  # 5 units per line
#     details_start_y = text_start_y - 1

#     # Draw company details
#     current_y = details_start_y
#     for i, detail in enumerate(company_details):
#         pdf.set_xy(105, current_y)
        
#         # Use different font weights for different lines
#         if i == 0: 
#             pdf.set_font(pdf.default_font, "B", 11)
        
#         pdf.cell(96, 5, detail, border=0, ln=0, align="C")
#         current_y += 3

#     # Optional: Add "MEDAS" if needed (smaller, at bottom)
#     if "MEDAS" in invoice_data.get('company_details', ''):
#         pdf.set_xy(105, current_y)
#         pdf.set_font(pdf.default_font, "I", 8)
#         pdf.cell(96, 4, "MEDAS", border=0, ln=0, align="C")

#     # Set Y position to continue after both boxes
#     pdf.set_y(max(y_after_left_box, y_signature_start + 6 + right_signature_box_height))

#     # Add space before jurisdiction text
#     pdf.ln(3)
#     pdf.set_font(pdf.default_font, "I", 10)
#     pdf.cell(0, 4, "SUBJECT TO AHMEDABAD JURISDICTION", ln=True, align="C")

#     pdf_bytes = pdf.output(dest="S").encode('latin-1') if isinstance(pdf.output(dest="S"), str) else pdf.output(dest="S")
#     return pdf_bytes
#     # # --- Signature Boxes (Side by Side) ---
#     # y_signature_start = pdf.get_y()

#     # # Left side - Buyer's Company Signature (Blank box for future use)
#     # pdf.set_font(pdf.default_font, "B", 10)
#     # pdf.cell(95, 6, "Buyer's Company Signature", border="LRT", ln=0, align="C")

#     # # Right side - Our Company Signature
#     # pdf.cell(96, 6, "For CM INFOTECH.", border="LRT", ln=1, align="C")

#     # # Create the signature boxes with DIFFERENT heights
#     # left_signature_box_height = 33
#     # right_signature_box_height = 33

#     # # Left signature box (Buyer - Blank)
#     # pdf.set_font(pdf.default_font, "I", 10)
#     # pdf.set_text_color(128, 128, 128)

#     # # Check if buyer logo is available
#     # buyer_logo_file = invoice_data.get('buyer', {}).get('logo_file')

#     # if buyer_logo_file:
#     #     try:
#     #         # Add buyer logo at the top of the left box
#     #         logo_width = 25
#     #         logo_x = 10 + (95 - logo_width) / 2
#     #         logo_y = pdf.get_y() + 4
            
#     #         # Add buyer company logo
#     #         pdf.image(buyer_logo_file, x=logo_x, y=logo_y, w=logo_width)
            
#     #         # Add buyer company name below logo
#     #         pdf.set_xy(10, logo_y + logo_width + 2)
#     #         pdf.set_font(pdf.default_font, "B", 9)
#     #         pdf.cell(95, 4, invoice_data['buyer']['name'], border=0, ln=1, align="C")
            
#     #         # Add signature line and text
#     #         pdf.set_xy(10, pdf.get_y() + 8)
#     #         pdf.set_font(pdf.default_font, "", 9)
#     #         pdf.cell(95, 4, "_________________________", border=0, ln=1, align="C")
#     #         pdf.cell(95, 4, "Authorized Signatory", border=0, ln=1, align="C")
            
#     #         # Draw the border around everything
#     #         pdf.set_xy(10, y_signature_start + 6)
#     #         pdf.cell(95, left_signature_box_height, "", border="LRB")
            
#     #         # Update Y position after left box
#     #         y_after_left_signature = y_signature_start + 6 + left_signature_box_height
            
#     #     except Exception as e:
#     #         st.warning(f"Could not add buyer logo: {e}")
#     #         # Fallback without logo
#     #         pdf.multi_cell(95, left_signature_box_height/5, "\n\n(Space for Buyer's Company\nStamp and Signature)", border="LRB", align="C")
#     #         y_after_left_signature = pdf.get_y()
#     # else:
#     #     # No buyer logo available, show original placeholder
#     #     pdf.multi_cell(95, left_signature_box_height/5, "\n\n\n(Space for Buyer's Company\nStamp and Signature)", border="LRB", align="C")
#     #     y_after_left_signature = pdf.get_y()

#     # # Right signature box (Our Company)
#     # pdf.set_xy(105, y_signature_start + 5)
#     # pdf.set_text_color(0, 0, 0)

#     # # Add stamp if available
#     # if stamp_file:
#     #     try:
#     #         stamp_width = 25
#     #         stamp_x = 105 + (96 - stamp_width) / 2
#     #         stamp_y = pdf.get_y() + 2
#     #         pdf.image(stamp_file, x=stamp_x, y=stamp_y, w=stamp_width)
#     #     except Exception as e:
#     #         st.warning(f"Could not add stamp: {e}")

#     # # Position for the signature text in right box
#     # pdf.set_xy(105, y_signature_start + 10 + right_signature_box_height - 10)
#     # pdf.set_font(pdf.default_font, "B", 10)
#     # pdf.cell(96, 5, "Authorized Signatory", border=0, ln=True, align="C")

#     # # Draw border for right signature box
#     # pdf.set_xy(105, y_signature_start + 6)
#     # pdf.cell(96, right_signature_box_height, "", border="LRB")

#     # # Set Y position to continue after both signature boxes
#     # pdf.set_y(max(y_after_left_signature, y_signature_start + 6 + right_signature_box_height))
#     # pdf.ln(6)
#     # pdf.set_font(pdf.default_font, "I", 10)
#     # pdf.cell(0, 4, "SUBJECT TO AHMEDABAD JURISDICTION", ln=True, align="C")

#     # pdf_bytes = pdf.output(dest="S").encode('latin-1') if isinstance(pdf.output(dest="S"), str) else pdf.output(dest="S")
#     # return pdf_bytes

# # --- PDF Class ---
# class PO_PDF(FPDF):
#     def __init__(self):
#         super().__init__()
#         self.set_auto_page_break(auto=False, margin=10)
#         self.set_left_margin(15)
#         self.set_right_margin(15)
#         self.logo_path = os.path.join(os.path.dirname(__file__),"logo_final.jpg")
#         font_dir = os.path.join(os.path.dirname(__file__), "fonts")
#         try:
#             self.add_font("Calibri", "", os.path.join(font_dir, "calibri.ttf"), uni=True)
#             self.add_font("Calibri", "B", os.path.join(font_dir, "calibrib.ttf"), uni=True)
#             self.add_font("Calibri", "I", os.path.join(font_dir, "calibrii.ttf"), uni=True)
#             self.add_font("Calibri", "BI", os.path.join(font_dir, "calibriz.ttf"), uni=True)
#             self.default_font = "Calibri"
#         except:
#             self.default_font = "Helvetica"

#         self.website_url = "https://cminfotech.com/"
#     def header(self):
#         self.ln(5)
#         if self.page_no() == 1:
#             # Logo (if available)
#             self.ln(1)
#             if self.logo_path and os.path.exists(self.logo_path):
#                 self.image(self.logo_path, x=155, y=8, w=50,link=self.website_url)
#                 # (self.logo_path, x=155, y=8, w=50)
#                 # (self.logo_path, x=160, y=5.5, w=45,link=self.website_url)
#                 # self.image(self.logo_path, x=150, y=10, w=40)
#             self.ln(4)
#             # Title
#             self.set_font(self.default_font, "BU", 15)
#             self.cell(0, 15, "PURCHASE ORDER", ln=True, align="C")
#             self.ln(1)

#             # PO info
#             self.set_font(self.default_font, "", 12)
#             # PO Number (right aligned)
#             self.set_xy(140,33)
#             self.multi_cell(60,4,
#                             f"PO No: {self.sanitize_text(st.session_state.po_number)}\n"
#                             f"Date: {self.sanitize_text(st.session_state.po_date)}")
#             # self.cell(0, 8, f"PO No: {self.sanitize_text(st.session_state.po_number)}", ln=1, align='R')
#             # # Date (right aligned, under PO Number)
#             # self.cell(0, 8, f"Date: {self.sanitize_text(st.session_state.po_date)}", ln=0, align='R')
#             # self.ln(4)

#     def footer(self):
#         # Position from bottom (same as invoice)
#         self.set_y(-12)
        
#         # Horizontal line
#         # self.line(self.l_margin, self.get_y(), self.w - self.r_margin, self.get_y())
#         # self.ln(2)
        
#         # Footer content - Computer generated text
#         # self.set_font("Helvetica", "I", 10)
#         # self.cell(0, 4, "This is a Computer Generated Quotation", ln=True, align="C")
        
#         # Company address
#         self.set_font("Helvetica", "", 10)
#         self.cell(0, 4, "E/402, Ganesh Glory 11, Near BSNL Office, Jagatpur - Chenpur Road, Jagatpur Village, Ahmedabad - 382481", ln=True, align="C")
        
#         # Clickable contact info (same as invoice)
#         self.set_font("Helvetica", "U", 10)
#         self.set_text_color(0, 0, 255)  # Blue for links
        
#         email1 = "info@cminfotech.com"
#         phone_number = "+91 873 391 5721"
#         website = "www.cminfotech.com"
        
#         # Center the contact information
#         contact_text = f"{email1} | {phone_number} | {website}"
#         contact_width = self.get_string_width(contact_text)
#         x_contact = (self.w - contact_width) / 2
        
#         self.set_x(x_contact)
#         self.cell(self.get_string_width(email1), 4, email1, link=f"mailto:{email1}")
#         self.set_x(x_contact + self.get_string_width(email1) + self.get_string_width(" | "))
#         self.cell(self.get_string_width(phone_number), 4, phone_number, link=f"tel:{phone_number}")
#         self.set_x(x_contact + self.get_string_width(email1) + self.get_string_width(" | ") + self.get_string_width(phone_number) + self.get_string_width(" | "))
#         self.cell(self.get_string_width(website), 4, website, link="https://www.cminfotech.com/")
        
#         self.set_text_color(0, 0, 0)


#     # def footer(self):
#     #     self.set_y(-18)
#     #     self.set_font(self.default_font, "", 10)
#     #     self.multi_cell(0, 4, "E402, Ganesh Glory 11, Near BSNL Office, Jagatpur - Chenpur Road, Ahmedabad - 382481\n", align="C")
#     #     self.set_text_color(0, 0, 255)
#     #     self.set_font(self.default_font, "U", 10)
#     #     # email1 = "cad@cmi.com"
#     #     email1 = "info@cminfotech.com "
#     #     phone_number =" +91 873 391 5721"
#     #     self.set_text_color(0, 0, 255)
#     #     self.cell(0, 4, f"{email1} | {phone_number}", ln=True, align="C", link=f"mailto:{email1}")
#     #     self.set_x((self.w - 80) / 2)
#     #     self.cell(0, 0, "", link=f"tel:{phone_number}")
#     #     self.set_x((self.w - 60) / 2)
#     #     website ="www.cminfotech.com"
#     #     self.set_text_color(0, 0, 255)
#     #     self.cell(60, 4, f"{website}", ln=True, align="C", link=website)
#     #     self.set_text_color(0, 0, 0)

#     def section_title(self, title):
#         self.set_font(self.default_font, "B", 12)
#         self.cell(0, 6, self.sanitize_text(title), ln=True)
#         self.ln(1)

#     def sanitize_text(self, text):
#         return text.encode('ascii', 'ignore').decode('ascii')
# def number_to_words(number):
#     """Convert number to words"""
#     try:
#         from num2words import num2words
#         return num2words(number, lang='en_IN').title() + " Rupees Only/-"
#     except ImportError:
#         # Simple fallback if num2words is not available
#         words = f"Rupees {number:,.2f} Only/-"
#         return words

# # If you don't have num2words installed, you can install it with:
# # pip install num2words
# def create_po_pdf(po_data, logo_path = "logo_final.jpg"):
#     pdf = PO_PDF()
#     pdf.logo_path = logo_path
#     pdf.add_page()

    
#     # Sanitize all input strings
#     sanitized_vendor_name = pdf.sanitize_text(po_data['vendor_name'])
#     sanitized_vendor_address = pdf.sanitize_text(po_data['vendor_address'])
#     sanitized_vendor_contact = pdf.sanitize_text(po_data['vendor_contact'])
#     sanitized_vendor_mobile = pdf.sanitize_text(po_data['vendor_mobile'])
#     sanitized_gst_no = pdf.sanitize_text(po_data['gst_no'])
#     sanitized_pan_no = pdf.sanitize_text(po_data['pan_no'])
#     sanitized_msme_no = pdf.sanitize_text(po_data['msme_no'])
#     sanitized_bill_to_company = pdf.sanitize_text(po_data['bill_to_company'])
#     sanitized_bill_to_address = pdf.sanitize_text(po_data['bill_to_address'])
#     sanitized_ship_to_company = pdf.sanitize_text(po_data['ship_to_company'])
#     sanitized_ship_to_address = pdf.sanitize_text(po_data['ship_to_address'])
#     sanitized_end_company = pdf.sanitize_text(po_data['end_company'])
#     sanitized_end_address = pdf.sanitize_text(po_data['end_address'])
#     sanitized_end_person = pdf.sanitize_text(po_data['end_person'])
#     sanitized_end_mobile = pdf.sanitize_text(po_data['end_mobile'])
#     sanitized_end_email = pdf.sanitize_text(po_data['end_email'])
#     sanitized_payment_terms = pdf.sanitize_text(po_data['payment_terms'])
#     sanitized_delivery_terms = pdf.sanitize_text(po_data['delivery_terms'])
#     sanitized_prepared_by = pdf.sanitize_text(po_data['prepared_by'])
#     sanitized_authorized_by = pdf.sanitize_text(po_data['authorized_by'])
#     sanitized_company_name = pdf.sanitize_text(po_data['company_name'])
    
#     # # --- Vendor & Bill/Ship ---
#     # pdf.set_font(pdf.default_font, "B", 12)
#     # pdf.section_title("To:")
#     # pdf.set_font(pdf.default_font, "B", 12)
#     # pdf.multi_cell(95, 5, sanitized_vendor_name)
#     # pdf.set_font(pdf.default_font, "", 12)
#     # pdf.multi_cell(95, 5, f"{sanitized_vendor_address}\nKind Attend: {sanitized_vendor_contact}\nMobile: {sanitized_vendor_mobile}")
#     # pdf.ln(5)
#     # # pdf.set_xy(110, pdf.get_y() - 20)
#     # # pdf.set_font(pdf.default_font, "B", 10)
#     # pdf.multi_cell(70, 5, f"Bill To: \n{sanitized_bill_to_company}\n{sanitized_bill_to_address}")
#     # pdf.set_xy(125, pdf.get_y() - 25)
#     # pdf.multi_cell(0, 5, f"Ship To: \n{sanitized_ship_to_company}\n{sanitized_ship_to_address}")
#     # pdf.ln(2)
#     # pdf.multi_cell(0, 5, f"GST NO: {sanitized_gst_no}\nPAN NO: {sanitized_pan_no}\nMSME Registration No: {sanitized_msme_no}")
#     # pdf.ln(2)
#     # --- Vendor & Bill/Ship ---
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.section_title("To:")

#     # Vendor Name (Bold)
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.multi_cell(90, 5, sanitized_vendor_name)

#     # Vendor Address (Normal)
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.multi_cell(90, 5, sanitized_vendor_address)

#     # Kind Attend: (Bold label + Normal value)
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.write(5, "Kind Attend: ")
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.multi_cell(95, 5, sanitized_vendor_contact)

#     # Mobile: (Bold label + Normal value)
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.write(5, "Mobile: ")
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.multi_cell(95, 5, sanitized_vendor_mobile)

#     pdf.ln(5)

#     # Save current Y position
#     start_y = pdf.get_y()

#     # --- BILL TO (Left Side) ---
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.cell(90, 5, "Bill To:", ln=1)
#     # pdf.set_x(10)

#     # Bill To - Company Name in Bold
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.multi_cell(90, 5, sanitized_bill_to_company)

#     # Bill To - Address in Normal
#     # pdf.set_x(10)
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.multi_cell(90, 5, sanitized_bill_to_address)

#     # Get Y position after Bill To
#     y_after_bill = pdf.get_y()

#     # --- SHIP TO (Right Side) ---
#     pdf.set_xy(110, start_y)
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.cell(90, 5, "Ship To:", ln=1)
#     pdf.set_x(110)

#     # Ship To - Company Name in Bold
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.multi_cell(90, 5, sanitized_ship_to_company)

#     # Ship To - Address in Normal
#     pdf.set_x(110)
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.multi_cell(90, 5, sanitized_ship_to_address)

#     # Get Y position after Ship To
#     y_after_ship = pdf.get_y()

#     # Set to the maximum Y position
#     pdf.set_y(max(y_after_bill, y_after_ship))
#     pdf.ln(2)
#     # GST NO:
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.write(5, "GST NO: ")
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.multi_cell(0, 5, sanitized_gst_no)

#     # PAN NO:
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.write(5, "PAN NO: ")
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.multi_cell(0, 5, sanitized_pan_no)

#     # MSME Registration No:
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.write(5, "MSME Registration No: ")
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.multi_cell(0, 5, sanitized_msme_no)

#     pdf.ln(2)
# #  --- Products Table ---
#     col_widths = [65, 22, 30, 25, 15, 22]
#     headers = ["Product", "Basic", "GST TAX @ 18%", "Per Unit Price", "Qty.", "Total"]
#     pdf.set_fill_color(220, 220, 220)
#     pdf.set_font(pdf.default_font, "B", 12)
#     for h, w in zip(headers, col_widths):
#         pdf.cell(w, 6, pdf.sanitize_text(h), border=1, align="C", fill=True)
#     pdf.ln()

#     pdf.set_font(pdf.default_font, "", 12)
#     line_height = 5

#     # Calculate total from all products
#     products_total = 0
#     for p in po_data["products"]:
#         gst_amt = p["basic"] * p["gst_percent"] / 100
#         per_unit_price = p["basic"] + gst_amt
#         total = per_unit_price * p["qty"]
#         products_total += total

#     # Calculate round off to make final amount whole number
#     rounded_total = round(products_total)
#     round_off = rounded_total - products_total

#     # Now display the products table WITH COMMA FORMATTING
#     for p in po_data["products"]:
#         gst_amt = p["basic"] * p["gst_percent"] / 100
#         per_unit_price = p["basic"] + gst_amt
#         total = per_unit_price * p["qty"]
#         name = pdf.sanitize_text(p["name"])

#         num_lines = pdf.multi_cell(col_widths[0], line_height, name, border=0, split_only=True)
#         max_lines = max(len(num_lines), 1)
#         row_height = line_height * max_lines

#         x_start = pdf.get_x()
#         y_start = pdf.get_y()

#         pdf.multi_cell(col_widths[0], line_height, name, border=1)
#         pdf.set_xy(x_start + col_widths[0], y_start)
#         pdf.cell(col_widths[1], row_height, f"{p['basic']:,.2f}", border=1, align="R")  # Added comma formatting
#         pdf.cell(col_widths[2], row_height, f"{gst_amt:,.2f}", border=1, align="R")    # Added comma formatting
#         pdf.cell(col_widths[3], row_height, f"{per_unit_price:,.2f}", border=1, align="R")  # Added comma formatting
#         pdf.cell(col_widths[4], row_height, f"{p['qty']:.2f}", border=1, align="C")
#         pdf.cell(col_widths[5], row_height, f"{total:,.2f}", border=1, align="R")      # Added comma formatting
#         pdf.ln(row_height)

#     # Round Off Row WITH COMMA FORMATTING
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.cell(sum(col_widths[:-1]), 6, "Round Off", border=1, align="R")
#     pdf.cell(col_widths[5], 6, f"{round_off:,.2f}", border=1, align="R")  # Added comma formatting
#     pdf.ln()

#     # Grand Total Row WITH COMMA FORMATTING
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.cell(sum(col_widths[:-1]), 6, "Final Amount to be Paid", border=1, align="R")
#     pdf.cell(col_widths[5], 6, f"{rounded_total:,.2f}", border=1, align="R")  # Added comma formatting
#     pdf.ln(4)

#     # --- Amount in Words ---
#     pdf.ln(5)
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.cell(45, 4, "Amount in Words")
#     pdf.cell(5, 4, ":")
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.multi_cell(0, 4, pdf.sanitize_text(po_data['amount_words']))
#     # pdf.ln(2)

#     # --- Terms & Conditions ---
#     # pdf.section_title("Terms & Conditions")
#     pdf.set_font(pdf.default_font, "B", 12)

#     # Taxes
#     pdf.cell(45, 5, "Taxes")
#     pdf.cell(5, 4, ":")
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.multi_cell(0, 5, f"As specified above")

#     # Payment
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.cell(45, 5, "Payment")
#     pdf.cell(5, 4, ":")
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.multi_cell(0, 5, f"{sanitized_payment_terms}")

#     # Delivery
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.cell(45, 5, "Delivery")
#     pdf.cell(5, 4, ":")
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.multi_cell(0, 5, f"{sanitized_delivery_terms}")

#     pdf.ln(2)

#     # --- End User ---
#     pdf.section_title("End User Details")
#     pdf.set_font(pdf.default_font, "", 12)

#     # Company Name
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.cell(45, 5, "Company Name")
#     pdf.cell(5, 4, ":")
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.multi_cell(0, 5, f"{sanitized_end_company}")

#     # Company Address
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.cell(45, 5, "Company Address")
#     pdf.cell(5, 4, ":")
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.multi_cell(0, 5, f"{sanitized_end_address}")
#     # Authorization Section

#     # Contact
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.cell(45, 5, "Contact")
#     pdf.cell(5, 4, ":")
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.multi_cell(0, 5, f"{sanitized_end_person}")

#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.cell(45, 5, "Mobile No:")
#     pdf.cell(5, 4, ":")
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.multi_cell(0, 5, f"{sanitized_end_mobile}")

#     # Email
#     pdf.set_font(pdf.default_font, "B", 12)
#     pdf.cell(45, 5, "Email")
#     pdf.cell(5, 4, ":")
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.multi_cell(0, 5, f"{sanitized_end_email}")

#     # pdf.ln(2)
#     # pdf.set_font(pdf.default_font, "B", 12)
#     # pdf.cell(45, 5, "Authorized By")
#     # pdf.cell(5, 4, ":")
#     # pdf.set_font(pdf.default_font, "", 12)
#     # pdf.multi_cell(0, 5, f"{sanitized_authorized_by}")
    

#     # --- Footer (Company Name + Stamp) that floats) ---
#     pdf.ln(5)
#     pdf.set_font(pdf.default_font, "", 12)
#     pdf.cell(0, 5, f"For, {sanitized_company_name}", ln=True, border=0, align="L")
#     stamp_path = os.path.join(os.path.dirname(__file__), "stamp.jpg")
#     if os.path.exists(stamp_path):
#         pdf.ln(2)
#         pdf.image(stamp_path, x=pdf.get_x(), y=pdf.get_y(), w=25)
#         pdf.ln(15)

#     pdf_bytes = pdf.output(dest="S").encode('latin-1')
#     return pdf_bytes

# # --- Utility to safely get string from session_state ---
# def safe_str_state(key, default=""):
#     """Ensure session_state value exists and is always a string."""
#     if key not in st.session_state or not isinstance(st.session_state[key], str):
#         st.session_state[key] = str(default)
#     return st.session_state[key] 

# # --- Image Management Functions ---
# def safe_image_path(image_path, default_name):
#     """Safely handle image paths, return None if file doesn't exist"""
#     if image_path and os.path.exists(image_path):
#         return image_path
#     else:
#         st.sidebar.warning(f"⚠ {default_name} not found")
#         return None

# def load_images_from_github():
#     """Download images from GitHub"""
#     logo_path = None
#     stamp_path = None
    
#     try:
#         # Download logo
#         logo_response = requests.get(LOGO_URL, timeout=10)
#         if logo_response.status_code == 200:
#             logo_path = "github_logo.jpg"
#             with open(logo_path, "wb") as f:
#                 f.write(logo_response.content)
#         else:
#             st.sidebar.warning(f"⚠ Could not load logo from GitHub (Status: {logo_response.status_code})")
#     except Exception as e:
#         st.sidebar.warning(f"⚠ Logo download failed: {str(e)}")
    
#     try:
#         # Download stamp
#         stamp_response = requests.get(STAMP_URL, timeout=10)
#         if stamp_response.status_code == 200:
#             stamp_path = "github_stamp.jpg"
#             with open(stamp_path, "wb") as f:
#                 f.write(stamp_response.content)
#         else:
#             st.sidebar.warning(f"⚠ Could not load stamp from GitHub (Status: {stamp_response.status_code})")
#     except Exception as e:
#         st.sidebar.warning(f"⚠ Stamp download failed: {str(e)}")
    
#     return logo_path, stamp_path

# def save_uploaded_file(uploaded_file, filename):
#     """Save uploaded file to disk"""
#     try:
#         with open(filename, "wb") as f:
#             f.write(uploaded_file.getbuffer())
#         return filename
#     except Exception as e:
#         st.sidebar.error(f"Error saving {filename}: {str(e)}")
#         return None

# # --- The main function with Logo/Stamp Management ---
# def main():
#     st.set_page_config(page_title="Document Generator", page_icon="📑", layout="wide")
#     st.title("📑 Document Generator - Invoice, PO & Quotation")

#     # --- Logo and Stamp Configuration in Sidebar ---
#     st.sidebar.header("📷 Company Branding")
    
#     # Option 1: Use GitHub images
#     use_github = st.sidebar.checkbox("Use GitHub Images", value=True, 
#                                    help="Use logo and stamp from GitHub repository")
    
#     # Option 2: Upload custom images
#     uploaded_logo = None
#     uploaded_stamp = None
    
#     if not use_github:
#         st.sidebar.subheader("Upload Custom Images")
#         uploaded_logo = st.sidebar.file_uploader("Upload Company Logo", 
#                                                type=["png", "jpg", "jpeg"], 
#                                                key="global_logo")
#         uploaded_stamp = st.sidebar.file_uploader("Upload Company Stamp", 
#                                                 type=["png", "jpg", "jpeg"], 
#                                                 key="global_stamp")
    
#     # Load images based on selection
#     global_logo_path = None
#     global_stamp_path = None
    
#     if use_github:
#         with st.sidebar.status("Loading images from GitHub..."):
#             global_logo_path, global_stamp_path = load_images_from_github()
            
#             if global_logo_path:
#                 st.sidebar.success("✓ GitHub logo loaded")
#             else:
#                 st.sidebar.error("❌ GitHub logo failed")
                
#             if global_stamp_path:
#                 st.sidebar.success("✓ GitHub stamp loaded")
#             else:
#                 st.sidebar.error("❌ GitHub stamp failed")
#     else:
#         if uploaded_logo:
#             global_logo_path = save_uploaded_file(uploaded_logo, "custom_logo.jpg")
#             if global_logo_path:
#                 st.sidebar.success("✓ Custom logo loaded")
        
#         if uploaded_stamp:
#             global_stamp_path = save_uploaded_file(uploaded_stamp, "custom_stamp.jpg")
#             if global_stamp_path:
#                 st.sidebar.success("✓ Custom stamp loaded")
    
#     # Display image status
#     st.sidebar.subheader("Image Status")
#     if global_logo_path:
#         st.sidebar.info("Logo: ✅ Loaded")
#     else:
#         st.sidebar.error("Logo: ❌ Not available")
    
#     if global_stamp_path:
#         st.sidebar.info("Stamp: ✅ Loaded")
#     else:
#         st.sidebar.error("Stamp: ❌ Not available")

#     # Add Data Debug Section
#     st.sidebar.header("🔄 Data Debug")
    
#     # Force refresh button
#     if st.sidebar.button("🔄 Force Refresh All Data", key="force_refresh_all"):
#         st.cache_data.clear()
#         st.sidebar.success("✅ All caches cleared! Data will reload.")
#         st.rerun()
    
#     # Check data files button
#     if st.sidebar.button("📊 Check Data Files"):
#         try:
#             # Check vendor.json
#             with open('vendor.json', 'r', encoding='utf-8') as f:
#                 vendor_data = json.load(f)
#             st.sidebar.success(f"✅ vendor.json: {len(vendor_data)} vendors")
#             if vendor_data:
#                 first_vendor = list(vendor_data.keys())[0]
#                 st.sidebar.info(f"First vendor: {first_vendor}")
#         except Exception as e:
#             st.sidebar.error(f"❌ vendor.json error: {e}")
        
#         try:
#             # Check endusers.json
#             with open('endusers.json', 'r', encoding='utf-8') as f:
#                 enduser_data = json.load(f)
#             st.sidebar.success(f"✅ endusers.json: {len(enduser_data)} end users")
#             if enduser_data:
#                 first_enduser = list(enduser_data.keys())[0]
#                 st.sidebar.info(f"First end user: {first_enduser}")
#         except Exception as e:
#             st.sidebar.error(f"❌ endusers.json error: {e}")

#     # --- Initialize Session State ---
#     # --- Initialize Session State ---
# # Quotation session states
#     if "quotation_seq" not in st.session_state:
#         st.session_state.quotation_seq = get_current_quotation_sequence()
#     if "quotation_products" not in st.session_state:
#         st.session_state.quotation_products = []
#     if "last_quotation_number" not in st.session_state:
#         st.session_state.last_quotation_number = ""
#     if "quotation_number" not in st.session_state:
#         st.session_state.quotation_number = generate_quotation_number("SD", st.session_state.quotation_seq)
#     if "current_quote_sales_person" not in st.session_state:
#         st.session_state.current_quote_sales_person = "SD"

#     # PO session states  
#     if "po_seq" not in st.session_state:
#         st.session_state.po_seq = get_current_po_sequence()
#     if "products" not in st.session_state:
#         st.session_state.products = []
#     if "company_name" not in st.session_state:
#         st.session_state.company_name = "CM INFOTECH"
#     if "po_number" not in st.session_state:
#         st.session_state.po_number = generate_po_number("CP", st.session_state.po_seq)
#     if "po_date" not in st.session_state:
#         st.session_state.po_date = datetime.date.today().strftime("%d-%m-%Y")
#     if "last_po_number" not in st.session_state:
#         st.session_state.last_po_number = ""
#     if "current_po_sales_person" not in st.session_state:
#         st.session_state.current_po_sales_person = "CP"
#     if "current_po_quarter" not in st.session_state:
#         st.session_state.current_po_quarter = get_current_quarter()

#     # Invoice session states
#     if "invoice_seq" not in st.session_state:
#         st.session_state.invoice_seq = get_current_invoice_sequence()
#     if "invoice_number" not in st.session_state:
#         st.session_state.invoice_number = generate_invoice_number(st.session_state.invoice_seq)
#     if "last_invoice_number" not in st.session_state:
#         st.session_state.last_invoice_number = ""
#     if "current_invoice_quarter" not in st.session_state:
#         st.session_state.current_invoice_quarter = get_current_quarter()

#     # Invoice buyer session states - ADDED
#     if "invoice_buyer_company" not in st.session_state:
#         st.session_state.invoice_buyer_company = "Baldridge & Associates Pvt Ltd."
#     if "invoice_buyer_address" not in st.session_state:
#         st.session_state.invoice_buyer_address = "406 Sakar East, Vadodara 390009"
#     if "invoice_buyer_gst" not in st.session_state:
#         st.session_state.invoice_buyer_gst = "24AAHCB9"
#     if "invoice_buyer_mobile" not in st.session_state:
#         st.session_state.invoice_buyer_mobile = "98987 91813"
#     if "invoice_buyer_email" not in st.session_state:
#         st.session_state.invoice_buyer_email = "dmistry@baseengr.com"
    
#                 #     st.session_state.invoice_buyer_mobile = enduser_data.get("mobile", "")
#                 # st.session_state.invoice_buyer_email = enduser_data.get("email", "")

#     # Vendor session states
#     if "po_vendor_name" not in st.session_state:
#         st.session_state.po_vendor_name = "Arkance IN Pvt. Ltd."
#     if "po_vendor_address" not in st.session_state:
#         st.session_state.po_vendor_address = "Unit 801-802, 8th Floor, Tower 1..."
#     if "po_vendor_contact" not in st.session_state:
#         st.session_state.po_vendor_contact = "Ms/Mr"
#     if "po_vendor_mobile" not in st.session_state:
#         st.session_state.po_vendor_mobile = "+91 1234567890"
#     if "po_gst_no" not in st.session_state:
#         st.session_state.po_gst_no = "24ANMPP4891R1ZX"
#     if "po_pan_no" not in st.session_state:
#         st.session_state.po_pan_no = "ANMPP4891R"
#     if "po_msme_no" not in st.session_state:
#         st.session_state.po_msme_no = "UDYAM-GJ-01-0117646"

#     # Quotation end user session states
#     if "quote_end_company" not in st.session_state:
#         st.session_state.quote_end_company = "Baldridge & Associates Pvt Ltd."
#     if "quote_end_address" not in st.session_state:
#         st.session_state.quote_end_address = "406 Sakar East, Vadodara 390009"
#     if "quote_end_person" not in st.session_state:
#         st.session_state.quote_end_person = "Mr. Dev"
#     if "quote_end_mobile" not in st.session_state:
#         st.session_state.quote_end_mobile = "1234567891"
#     if "quote_end_email" not in st.session_state:
#         st.session_state.quote_end_email = "info@company.com"
#     if "quote_end_gst_no" not in st.session_state:
#         st.session_state.quote_end_gst_no = "24AAHCB9"

#     # PO end user session states - ADDED
#     if "po_end_company" not in st.session_state:
#         st.session_state.po_end_company = "Baldridge & Associates Pvt Ltd."
#     if "po_end_address" not in st.session_state:
#         st.session_state.po_end_address = "406 Sakar East, Vadodara 390009"
#     if "po_end_person" not in st.session_state:
#         st.session_state.po_end_person = "Mr. Dev"
#     if "po_end_mobile" not in st.session_state:
#         st.session_state.po_end_mobile = "1234567891"
#     if "po_end_email" not in st.session_state:
#         st.session_state.po_end_email = "info@company.com"
#     if "po_end_gst_no" not in st.session_state:
#         st.session_state.po_end_gst_no = "24AAHCB9"

#     # PO bill to/ship to session states - ADDED
#     if "po_bill_to_company" not in st.session_state:
#         st.session_state.po_bill_to_company = "CM INFOTECH"
#     if "po_bill_to_address" not in st.session_state:
#         st.session_state.po_bill_to_address = "E/402, Ganesh Glory 11, Near BSNL Office, Jagatpur Chenpur Road, Jagatpur Village, Ahmedabad - 382481"
#     if "po_ship_to_company" not in st.session_state:
#         st.session_state.po_ship_to_company = "CM INFOTECH"
#     if "po_ship_to_address" not in st.session_state:
#         st.session_state.po_ship_to_address = "E/402, Ganesh Glory 11, Near BSNL Office, Jagatpur Chenpur Road, Jagatpur Village, Ahmedabad - 382481"

#     # --- Upload Excel and Load Vendor/End User ---
#     uploaded_excel = st.file_uploader("📂 Upload Vendor & End User Excel", type=["xlsx"])

#     if uploaded_excel:
#         vendors_df = pd.read_excel(uploaded_excel, sheet_name="Vendors", dtype={"Mobile": str})
#         endusers_df = pd.read_excel(uploaded_excel, sheet_name="EndUsers")

#         st.success("✅ Excel loaded successfully!")

#         # --- Select Vendor ---
#         vendor_name = st.selectbox("Select Vendor", vendors_df["Vendor Name"].unique())
#         vendor = vendors_df[vendors_df["Vendor Name"] == vendor_name].iloc[0]

#         # --- Select End User ---
#         end_user_name = st.selectbox("Select End User", endusers_df["End User Company"].unique())
#         end_user = endusers_df[endusers_df["End User Company"] == end_user_name].iloc[0]

#         # --- Clean and Convert Mobile (avoid float or NaN issues) ---
#         def safe_strip(value):
#             """Safely convert any value to string and strip whitespace."""
#             try:
#                 if pd.isna(value):
#                     return ""
#                 return str(value).split(".")[0].strip()
#             except Exception:
#                 return ""

#         vendor_mobile = safe_strip(vendor.get("Mobile", ""))
#         End_user_mobile = safe_strip(end_user.get("End Mobile", ""))

#         # Save to session_state (so Invoice & PO can use)
#         st.session_state.po_vendor_name = vendor["Vendor Name"]
#         st.session_state.po_vendor_address = vendor["Vendor Address"]
#         st.session_state.po_vendor_contact = vendor["Contact Person"]
#         st.session_state.po_vendor_mobile = vendor_mobile
#         st.session_state.po_end_company = end_user["End User Company"]
#         st.session_state.po_end_address = end_user["End User Address"]
#         st.session_state.po_end_person = end_user["End User Contact"]
#         st.session_state.po_end_mobile = End_user_mobile
#         st.session_state.po_end_email = end_user["End User Email"]
#         st.session_state.po_end_gst_no = end_user["GST NO"]

#         st.info("Vendor & End User details auto-filled from Excel ✅")

#     # Create tabs for different document types
#     tab1, tab2, tab3 = st.tabs(["Quotation Generator", "Purchase Order Generator", "Tax Invoice Generator"])

#     # --- Tab 1: Quotation Generator ---
#     with tab1:
#         if global_logo_path and os.path.exists(global_logo_path):
#             st.image(global_logo_path, width=150)
#             st.markdown("### Quotation Generator")
#         else:
#             st.header("Quotation Generator")  
        
#         today = datetime.date.today()
#         current_quarter = get_current_quarter()
        
#         # Sales Person Selection - ONLY ONE SELECTION
#         st.sidebar.header("Quotation Settings")
#         sales_person = st.sidebar.selectbox("Select Sales Person", 
#                                         options=list(SALES_PERSON_MAPPING.keys()), 
#                                         format_func=lambda x: f"{x} - {SALES_PERSON_MAPPING[x]['name']}",
#                                         key="quote_sales_person")
        
#         # Get current sales person info
#         current_sales_person_info = SALES_PERSON_MAPPING.get(sales_person, SALES_PERSON_MAPPING['SD'])
        
#         # Generate quotation number based on selected sales person
#         def get_quotation_number():
#             if st.session_state.last_quotation_number:
#                 try:
#                     last_prefix, last_sales_person, last_quarter, last_date, last_year_range, last_sequence = parse_quotation_number(st.session_state.last_quotation_number)
                    
#                     if last_sales_person == sales_person and last_quarter == current_quarter:
#                         next_sequence = get_next_sequence_number(st.session_state.last_quotation_number)
#                         return generate_quotation_number(sales_person, next_sequence)
#                     else:
#                         return generate_quotation_number(sales_person, 1)
#                 except:
#                     return generate_quotation_number(sales_person, st.session_state.quotation_seq)
#             else:
#                 return generate_quotation_number(sales_person, st.session_state.quotation_seq)
        
#         # Initialize or update quotation number when sales person changes
#         if "current_quote_sales_person" not in st.session_state:
#             st.session_state.current_quote_sales_person = sales_person
#             st.session_state.quotation_number = get_quotation_number()
        
#         # Update quotation number if sales person changes or quarter changes
#         if (st.session_state.current_quote_sales_person != sales_person or 
#             st.session_state.get('current_quarter', '') != current_quarter):
#             st.session_state.current_quote_sales_person = sales_person
#             st.session_state.current_quarter = current_quarter
#             st.session_state.quotation_number = get_quotation_number()
        
#         # Display current sales person info
#         st.sidebar.info(f"**Current Sales Person:** {current_sales_person_info['name']}")
#         st.sidebar.info(f"**Current Quarter:** {current_quarter}")
        
#         # Show auto-generated breakdown
#         try:
#             prefix, current_sp, quarter, date_part, year_range, sequence = parse_quotation_number(st.session_state.quotation_number)
#             st.sidebar.success(f"**Auto-generated Quotation Number**")
#             st.sidebar.info(f"**Format:** {current_sp}/{quarter}/{date_part}/{year_range}_{sequence}")
#         except:
#             st.sidebar.warning("Could not parse quotation number")
        
#         # Editable quotation number WITHOUT sales person selection
#         st.sidebar.subheader("Quotation Number Editor")
        
#         # Parse current quotation number for editing
#         try:
#             current_prefix, current_sp, current_q, current_date, current_year_range, current_seq = parse_quotation_number(st.session_state.quotation_number)
            
#             # Create editable components (NO SALES PERSON SELECTION)
#             col1, col2, col3, col4 = st.sidebar.columns([1, 2, 2, 1])
            
#             with col1:
#                 st.text_input("Sales Person", value=current_sp, key="quote_sp_display", disabled=True)
            
#             with col2:
#                 new_date = st.text_input("Date", value=current_date, key="quote_date_edit")
            
#             with col3:
#                 new_year_range = st.text_input("Year Range", value=current_year_range, key="quote_year_edit")
            
#             with col4:
#                 new_sequence = st.number_input("Sequence", 
#                                             min_value=1, 
#                                             value=int(current_seq), 
#                                             step=1,
#                                             key="quote_seq_edit")
            
#             # Construct new quotation number using the SELECTED sales person, not the edited one
#             new_quotation_number = f"CMI/{sales_person}/{current_q}/{new_date}/{new_year_range}_{new_sequence:03d}"
            
#             # Update if changed
#             if new_quotation_number != st.session_state.quotation_number:
#                 st.session_state.quotation_number = new_quotation_number
                
#         except Exception as e:
#             st.sidebar.error(f"Error parsing quotation number: {e}")
#             st.session_state.quotation_number = generate_quotation_number(sales_person, st.session_state.quotation_seq)
        
#         # Display final quotation number
#         st.sidebar.code(st.session_state.quotation_number)
        
#         quotation_auto_increment = st.sidebar.checkbox("Auto-increment Sequence", value=True, key="quote_auto_increment")
        
#         if st.sidebar.button("Reset to Auto-generate", use_container_width=True):
#             st.session_state.quotation_seq = 1
#             st.session_state.last_quotation_number = ""
#             st.session_state.quotation_number = get_quotation_number()
#             st.sidebar.success("Quotation number reset to auto-generated")
#             st.rerun()
        
#         # Main form
#         col1, col2 = st.columns([1, 1])
        
#         with col1:
#             st.header("Recipient Details")
            
#             # REPLACE VENDOR DROPDOWN WITH END USER DROPDOWN
#             # Track selection changes for Quotation End User
#             if 'prev_enduser_quote' not in st.session_state:
#                 st.session_state.prev_enduser_quote = "Select End User"
#             if 'prev_contact_quote' not in st.session_state:
#                 st.session_state.prev_contact_quote = ""

#             selected_enduser_quote = st.selectbox(
#                 "Select Company", 
#                 options=get_enduser_dropdown_options(),
#                 key="enduser_dropdown_quote"
#             )
            
#             # UPDATE END USER FIELDS WHEN DROPDOWN SELECTION CHANGES FOR QUOTATION
#             enduser_changed = selected_enduser_quote != st.session_state.prev_enduser_quote
#             if enduser_changed:
#                 st.session_state.prev_enduser_quote = selected_enduser_quote
#                 st.session_state.prev_contact_quote = "" # Reset contact tracker on company change
                
#             enduser_data = END_USER_DATABASE.get(selected_enduser_quote, {}) if selected_enduser_quote != "Select End User" else {}
#             contacts = get_contacts_list(enduser_data)
#             contact_names = get_contact_dropdown_options(contacts)
            
#             # Contact person dropdown
#             selected_contact_quote = st.selectbox(
#                 "Select Contact Person",
#                 options=contact_names,
#                 key="contact_dropdown_quote"
#             )
#             contact_changed = selected_contact_quote != st.session_state.prev_contact_quote

#             if enduser_changed or contact_changed:
#                 st.session_state.prev_contact_quote = selected_contact_quote
#                 contact_idx = contact_names.index(selected_contact_quote) if selected_contact_quote in contact_names else 0
                
#                 if selected_enduser_quote != "Select End User":
#                     st.session_state.quote_end_company = selected_enduser_quote
#                     st.session_state.quote_end_address = enduser_data.get("address", "")
#                     st.session_state.quote_end_gst_no = enduser_data.get("gst_no", "")
                    
#                     if contacts and contact_idx < len(contacts):
#                         sel_contact = contacts[contact_idx]
#                         st.session_state.quote_end_person = sel_contact.get("name", "")
#                         st.session_state.quote_end_mobile = sel_contact.get("mobile", "")
#                         st.session_state.quote_end_email = sel_contact.get("email", "")
#                     else:
#                         st.session_state.quote_end_person = ""
#                         st.session_state.quote_end_mobile = ""
#                         st.session_state.quote_end_email = ""
#                 st.rerun()
            
#             # UPDATE TEXT INPUT FIELDS TO USE END USER DATA INSTEAD OF VENDOR DATA
#             vendor_name = st.text_input("Company Name", key="quote_end_company")
#             vendor_address = st.text_area("Company Address", key="quote_end_address")
#             vendor_email = st.text_input("Email", key="quote_end_email")
#             vendor_contact = st.text_input("Contact Person (Kind Attention)", key="quote_end_person")
#             vendor_mobile = st.text_input("Mobile", key="quote_end_mobile")
            
#             # You can also add GST field if needed
#             vendor_gst = st.text_input("GST No (Optional)", key="quote_end_gst_no")

#             st.header("Quotation Details")
#             price_validity = st.text_input("Price Validity", "10 days from Quotation date", key="quote_price_validity")
#             subject_line = st.text_input("Subject", "Proposal for Adobe Commercial Software License", key="quote_subject")
#             intro_paragraphs_1 = st.text_area("Introduction Paragraph",
#             """This is with reference to your requirement for Adobe Software. It gives us great pleasure to know that we are being considered by you and are invited to fulfill the requirements of your organization. """,
#             key="quote_intro"
#             )

        
#         with col2:
#             st.header("Products & Services")
            
#             # Add input fields for both annexure and quotation title
#             col_annexure, col_title = st.columns(2)
            
#             with col_annexure:
#                 annexure_text = st.text_input(
#                     "Annexure Text", 
#                     "Annexure I - Commercials", 
#                     key="quote_annexure_input",
#                     help="Enter annexure text (e.g., Annexure I - Commercials, Annexure II - Terms)"
#                 )
            
#             with col_title:
#                 quotation_title = st.text_input(
#                     "Quotation Title", 
#                     "Quotation for Adobe Software", 
#                     key="quote_title_input",
#                     help="Enter the main title that will appear below annexure"
#                 )
            
#             # --- SAME PRODUCT SELECTION LOGIC AS PO ---
#             st.subheader("Add Products")
#             selected_product = st.selectbox("Select from Catalog", [""] + list(PRODUCT_CATALOG.keys()), key="quote_product_select_catalog")
            
#             if st.button("➕ Add Selected Product", key="quote_add_selected_product"):
#                 if selected_product:
#                     details = PRODUCT_CATALOG[selected_product]
#                     st.session_state.quotation_products.append({
#                         "name": selected_product,
#                         "basic": details["basic"],
#                         "gst_percent": details["gst_percent"],
#                         "qty": 1.0,
#                     })
#                     st.success(f"{selected_product} added!")
            
#             if st.button("➕ Add Empty Product", key="quote_add_empty_product"):
#                 st.session_state.quotation_products.append({"name": "New Product", "basic": 0.0, "gst_percent": 18.0, "qty": 1.0})

#             # Display current products with EDITABLE fields (same as PO)
#             st.subheader("Current Products")
#             for i, p in enumerate(st.session_state.quotation_products):
#                 with st.expander(f"Product {i+1}: {p['name']}", expanded=i == 0):
#                     st.session_state.quotation_products[i]["name"] = st.text_input("Name", p["name"], key=f"quote_name_{i}")
#                     st.session_state.quotation_products[i]["basic"] = st.number_input("Basic (₹)", p["basic"], format="%.2f", key=f"quote_basic_{i}")
#                     st.session_state.quotation_products[i]["gst_percent"] = st.number_input("GST %", p["gst_percent"], format="%.1f", key=f"quote_gst_{i}")
#                     st.session_state.quotation_products[i]["qty"] = st.number_input("Qty", p["qty"], format="%.2f", key=f"quote_qty_{i}")
#                     if st.button("Remove", key=f"quote_remove_{i}"):
#                         st.session_state.quotation_products.pop(i)
#                         st.rerun()
        
#         # Preview and Generate Section
#         st.header("Preview & Generate Quotation")
        
#         # Show the current quotation number prominently with sales person info
#         st.info(f"**Quotation Number:** {st.session_state.quotation_number}")
#         st.info(f"**Sales Person:** {current_sales_person_info['name']} ({sales_person}) - {current_sales_person_info['email']}")
        
#         # Calculate totals
#         totals = calculate_quotation_totals(st.session_state.quotation_products)
        
#         # Preview and totals calculation (same as PO)
#         total_base = sum(p["basic"] * p["qty"] for p in st.session_state.quotation_products)
#         total_gst = sum(p["basic"] * p["gst_percent"] / 100 * p["qty"] for p in st.session_state.quotation_products)
#         grand_total = total_base + total_gst
#         amount_words = num2words(grand_total, to="currency", currency="INR").title()
        
#         col3, col4, col5 = st.columns(3)
#         with col3:
#             st.metric("Total Base Amount", f"₹{total_base:,.2f}")
#         with col4:
#             st.metric("Total GST", f"₹{total_gst:,.2f}")
#         with col5:
#             st.metric("Grand Total", f"₹{grand_total:,.2f}")
        
#         # Use global images
#         st.subheader("Company Branding")
#         st.info("Using global logo and stamp from sidebar settings")
#         logo_path = global_logo_path
#         stamp_path = global_stamp_path

#         if not logo_path:
#             st.warning("⚠ No company logo available")
#         if not stamp_path:
#             st.warning("⚠ No company stamp available")
        
#         if st.button("Generate Quotation PDF", type="primary", use_container_width=True, key="generate_quote"):
#             if not st.session_state.quotation_products:
#                 st.error("Please add at least one product to generate the quotation.")
#             else:
#                 # Calculate total from all products (same as PO logic)
#                 products_total = 0
#                 for p in st.session_state.quotation_products:
#                     gst_amt = p["basic"] * p["gst_percent"] / 100
#                     per_unit_price = p["basic"] + gst_amt
#                     total = per_unit_price * p["qty"]
#                     products_total += total

#                 # Calculate round off to make final amount whole number (same as PO)
#                 rounded_total = round(products_total)
#                 round_off = rounded_total - products_total

#                 # Update grand_total and amount_words with rounded amount
#                 grand_total = rounded_total
#                 amount_words = number_to_words(rounded_total)

#                 quotation_data = {
#                     "quotation_number": st.session_state.quotation_number,
#                     "quotation_date": today.strftime("%d-%m-%Y"),
#                     "vendor_name": vendor_name,
#                     "vendor_address": vendor_address,
#                     "vendor_email": vendor_email,
#                     "vendor_contact": vendor_contact,
#                     "vendor_mobile": vendor_mobile,
#                     "products": st.session_state.quotation_products,
#                     "price_validity": price_validity,
#                     "grand_total": grand_total,
#                     "round_off": round_off,
#                     "amount_words": amount_words,
#                     "subject": subject_line,
#                     "intro_paragraph": intro_paragraphs_1,
#                     "product_name": selected_product if selected_product else "Software",   
#                     "sales_person_code": sales_person,  
#                     "annexure_text": annexure_text,  
#                     "quotation_title": quotation_title
#                 }
                
#                 try:
#                     pdf_bytes = create_quotation_pdf(quotation_data, logo_path, stamp_path)
                    
#                     # Store the last quotation number for sequence tracking
#                     st.session_state.last_quotation_number = st.session_state.quotation_number
                    
#                     # Auto-increment for next quotation
#                     if quotation_auto_increment:
#                         next_sequence = get_next_quotation_sequence()
#                         st.session_state.quotation_seq = next_sequence
                    
#                     st.success("✅ Quotation generated successfully!")
#                     st.info(f"📧 Sales Person: {current_sales_person_info['name']}")
                    
#                     # Download button
#                     st.download_button(
#                         "⬇ Download Quotation PDF",
#                         data=pdf_bytes,
#                         file_name=f"{vendor_name}_{st.session_state.quotation_number.replace('/', '_')}.pdf",
#                         mime="application/pdf",
#                         use_container_width=True
#                     )
                    
#                 except Exception as e:
#                     st.error(f"Error generating PDF: {str(e)}")

                
#     # --- Tab 2: Purchase Order Generator ---
#     with tab2:
#         if global_logo_path and os.path.exists(global_logo_path):
#             st.image(global_logo_path, width=150)
#             st.markdown("### Purchase Order Generator")
#         else:
#             st.header("Purchase Order Generator")  
        
#         today = datetime.date.today()
#         current_quarter = get_current_quarter()
        
#         # PO Settings in sidebar for this tab
#         st.sidebar.header("PO Settings")
        
#         # Sales Person Selection for PO
#         po_sales_person = st.sidebar.selectbox("Select Sales Person", 
#                                             options=list(SALES_PERSON_MAPPING.keys()), 
#                                             format_func=lambda x: f"{x} - {SALES_PERSON_MAPPING[x]['name']}",
#                                             key="po_sales_person_select")
        
#         # Get current sales person info
#         current_sales_person_info = SALES_PERSON_MAPPING.get(po_sales_person, SALES_PERSON_MAPPING['CP'])
        
#         # Generate PO number based on selected sales person
#         def get_po_number():
#             if st.session_state.last_po_number:
#                 try:
#                     last_prefix, last_sales_person, last_year, last_quarter, last_sequence = parse_po_number(st.session_state.last_po_number)
                    
#                     if last_sales_person == po_sales_person and last_quarter == current_quarter:
#                         next_sequence = get_next_sequence_number_po(st.session_state.last_po_number)
#                         return generate_po_number(po_sales_person, next_sequence)
#                     else:
#                         return generate_po_number(po_sales_person, 1)
#                 except:
#                     return generate_po_number(po_sales_person, st.session_state.po_seq)
#             else:
#                 return generate_po_number(po_sales_person, st.session_state.po_seq)
        
#         # Initialize or update PO number when sales person changes
#         if "current_po_sales_person" not in st.session_state:
#             st.session_state.current_po_sales_person = po_sales_person
#             st.session_state.po_number = get_po_number()
        
#         # Update PO number if sales person changes or quarter changes
#         if (st.session_state.current_po_sales_person != po_sales_person or 
#             st.session_state.get('current_po_quarter', '') != current_quarter):
#             st.session_state.current_po_sales_person = po_sales_person
#             st.session_state.current_po_quarter = current_quarter
#             st.session_state.po_number = get_po_number()
        
#         # Display current sales person info
#         st.sidebar.info(f"**Current Sales Person:** {current_sales_person_info['name']}")
#         st.sidebar.info(f"**Current Quarter:** {current_quarter}")
        
#         # Show auto-generated breakdown
#         try:
#             prefix, current_sp, year, quarter, sequence = parse_po_number(st.session_state.po_number)
#             st.sidebar.success(f"**Auto-generated PO Number**")
#             st.sidebar.info(f"**Format:** {current_sp}/{year}/{quarter}_{sequence}")
#         except:
#             st.sidebar.warning("Could not parse PO number")
        
#         # Editable PO number WITH sales person selection
#         st.sidebar.subheader("PO Number Editor")
        
#         # Parse current PO number for editing
#         try:
#             current_prefix, current_sp, current_year, current_q, current_seq = parse_po_number(st.session_state.po_number)
            
#             # Create editable components
#             col1, col2, col3, col4 = st.sidebar.columns([1, 2, 2, 1])
            
#             with col1:
#                 st.text_input("Sales Person", value=current_sp, key="po_sp_display", disabled=True)
            
#             with col2:
#                 new_year = st.text_input("Year", value=current_year, key="po_year_edit")
            
#             with col3:
#                 new_quarter = st.text_input("Quarter", value=current_q, key="po_quarter_edit")
            
#             with col4:
#                 new_sequence = st.number_input("Sequence", 
#                                             min_value=1, 
#                                             value=int(current_seq), 
#                                             step=1,
#                                             key="po_seq_edit")
            
#             # Construct new PO number using the SELECTED sales person, not the edited one
#             new_po_number = f"CMI/{po_sales_person}/{new_year}/{new_quarter}_{new_sequence:03d}"
            
#             # Update if changed
#             if new_po_number != st.session_state.po_number:
#                 st.session_state.po_number = new_po_number
                
#         except Exception as e:
#             st.sidebar.error(f"Error parsing PO number: {e}")
#             st.session_state.po_number = generate_po_number(po_sales_person, st.session_state.po_seq)
        
#         # Display final PO number
#         st.sidebar.code(st.session_state.po_number)
        
#         po_auto_increment = st.sidebar.checkbox("Auto-increment Sequence", value=True, key="po_auto_increment_checkbox")
        
#         if st.sidebar.button("Reset to Auto-generate", use_container_width=True, key="po_reset_auto_generate"):
#             st.session_state.po_seq = 1
#             st.session_state.last_po_number = ""
#             st.session_state.po_number = get_po_number()
#             st.sidebar.success("PO number reset to auto-generated")
#             st.rerun()
        
#         # Add Force Refresh Vendor Data button in PO tab sidebar
#         if st.sidebar.button("🔄 Force Refresh Vendor Data", key="force_refresh_vendor_po"):
#             st.cache_data.clear()
#             st.sidebar.success("✅ Vendor data cache cleared!")
#             st.rerun()
        
#         # Single tab with two columns
#         col1, col2 = st.columns(2)
        
#         with col1:
#             st.subheader("Vendor & End User Details")
            
#             # Vendor Selection - SHOW DEBUG INFO
#             vendor_options = get_vendor_dropdown_options()
#             st.sidebar.info(f"Vendor dropdown options: {len(vendor_options)} items")
            
#             # Track selection changes for PO Vendor
#             if 'prev_vendor_po' not in st.session_state:
#                 st.session_state.prev_vendor_po = "Select Vendor"
#             if 'prev_vendor_contact_po' not in st.session_state:
#                 st.session_state.prev_vendor_contact_po = ""

#             selected_vendor = st.selectbox(
#                 "Select Vendor", 
#                 options=vendor_options,
#                 key="vendor_dropdown_po"
#             )
            
#             # UPDATE VENDOR FIELDS WHEN DROPDOWN SELECTION CHANGES
#             vendor_changed = selected_vendor != st.session_state.prev_vendor_po
#             if vendor_changed:
#                 st.session_state.prev_vendor_po = selected_vendor
#                 st.session_state.prev_vendor_contact_po = ""
                
#             vendor_data = VENDOR_DATABASE.get(selected_vendor, {}) if selected_vendor != "Select Vendor" else {}
#             contacts = get_contacts_list(vendor_data)
#             contact_names = get_contact_dropdown_options(contacts)
            
#             # Contact person dropdown for vendor
#             selected_vendor_contact = st.selectbox(
#                 "Select Vendor Contact",
#                 options=contact_names,
#                 key="vendor_contact_dropdown_po"
#             )
#             vendor_contact_changed = selected_vendor_contact != st.session_state.prev_vendor_contact_po

#             if vendor_changed or vendor_contact_changed:
#                 st.session_state.prev_vendor_contact_po = selected_vendor_contact
#                 contact_idx = contact_names.index(selected_vendor_contact) if selected_vendor_contact in contact_names else 0
                
#                 if selected_vendor != "Select Vendor":
#                     st.session_state.po_vendor_name = selected_vendor
#                     st.session_state.po_vendor_address = vendor_data.get("address", "")
#                     st.session_state.po_gst_no = vendor_data.get("gst_no", "")
#                     st.session_state.po_pan_no = vendor_data.get("pan_no", "")
#                     st.session_state.po_msme_no = vendor_data.get("msme_no", "")
                    
#                     if contacts and contact_idx < len(contacts):
#                         sel_contact = contacts[contact_idx]
#                         st.session_state.po_vendor_contact = sel_contact.get("name", "")
#                         st.session_state.po_vendor_mobile = sel_contact.get("mobile", "")
#                     else:
#                         st.session_state.po_vendor_contact = ""
#                         st.session_state.po_vendor_mobile = ""
#                 st.rerun()
            
#             st.subheader("Vendor Details")
#             vendor_name = st.text_input(
#                 "Vendor Name",
#                 key="po_vendor_name"
#             )
#             vendor_address = st.text_area(
#                 "Vendor Address",
#                 key="po_vendor_address"
#             )
#             vendor_contact = st.text_input(
#                 "Contact Person",
#                 key="po_vendor_contact"
#             )
#             vendor_mobile = st.text_input(
#                 "Mobile",
#                 key="po_vendor_mobile"
#             )
            
#             st.subheader("End User Details")
            
#             # End User Dropdown
#             # Track selection changes for PO End User
#             if 'prev_enduser_po' not in st.session_state:
#                 st.session_state.prev_enduser_po = "Select End User"
#             if 'prev_enduser_contact_po' not in st.session_state:
#                 st.session_state.prev_enduser_contact_po = ""

#             selected_enduser = st.selectbox(
#                 "Select End User", 
#                 options=get_enduser_dropdown_options(),
#                 key="enduser_dropdown_po"
#             )
            
#             # Update end user fields when dropdown selection changes
#             enduser_po_changed = selected_enduser != st.session_state.prev_enduser_po
#             if enduser_po_changed:
#                 st.session_state.prev_enduser_po = selected_enduser
#                 st.session_state.prev_enduser_contact_po = ""
                
#             enduser_data = END_USER_DATABASE.get(selected_enduser, {}) if selected_enduser != "Select End User" else {}
#             contacts = get_contacts_list(enduser_data)
#             contact_names = get_contact_dropdown_options(contacts)
            
#             # Contact person dropdown for end user
#             selected_enduser_contact = st.selectbox(
#                 "Select End User Contact",
#                 options=contact_names,
#                 key="enduser_contact_dropdown_po"
#             )
#             enduser_contact_changed = selected_enduser_contact != st.session_state.prev_enduser_contact_po

#             if enduser_po_changed or enduser_contact_changed:
#                 st.session_state.prev_enduser_contact_po = selected_enduser_contact
#                 contact_idx = contact_names.index(selected_enduser_contact) if selected_enduser_contact in contact_names else 0
                
#                 if selected_enduser != "Select End User":
#                     st.session_state.po_end_company = selected_enduser
#                     st.session_state.po_end_address = enduser_data.get("address", "")
#                     st.session_state.po_end_gst_no = enduser_data.get("gst_no", "")
                    
#                     if contacts and contact_idx < len(contacts):
#                         sel_contact = contacts[contact_idx]
#                         st.session_state.po_end_person = sel_contact.get("name", "")
#                         st.session_state.po_end_mobile = sel_contact.get("mobile", "")
#                         st.session_state.po_end_email = sel_contact.get("email", "")
#                     else:
#                         st.session_state.po_end_person = ""
#                         st.session_state.po_end_mobile = ""
#                         st.session_state.po_end_email = ""
#                 st.rerun()
            
#             end_company = st.text_input(
#                 "End User Company",
#                 key="po_end_company"
#             )
#             end_address = st.text_area(
#                 "End User Address",
#                 key="po_end_address"
#             )
#             end_person = st.text_input(
#                 "End User Contact",
#                 key="po_end_person"
#             )
#             end_mobile = st.text_input(
#                 "End Mobile",
#                 key="po_end_mobile"
#             )
#             end_email = st.text_input(
#                 "End User Email",
#                 key="po_end_email"
#             )
            
#             # Products Section under End User
#             st.subheader("Products")
#             selected_product = st.selectbox("Select from Catalog", [""] + list(PRODUCT_CATALOG.keys()), key="po_product_select_catalog")
            
#             col_add1, col_add2 = st.columns(2)
#             with col_add1:
#                 if st.button("➕ Add Selected Product", key="po_add_selected_product", use_container_width=True):
#                     if selected_product:
#                         details = PRODUCT_CATALOG[selected_product]
#                         st.session_state.products.append({
#                             "name": selected_product,
#                             "basic": details["basic"],
#                             "gst_percent": details["gst_percent"],
#                             "qty": 1.0,
#                         })
#                         st.success(f"{selected_product} added!")
#                         st.rerun()
#             with col_add2:
#                 if st.button("➕ Add Empty Product", key="po_add_empty_product", use_container_width=True):
#                     st.session_state.products.append({"name": "New Product", "basic": 0.0, "gst_percent": 18.0, "qty": 1.0})
#                     st.rerun()

#             # Display products
#             for i, p in enumerate(st.session_state.products):
#                 with st.expander(f"Product {i+1}: {p['name']}", expanded=True):
#                     col_prod1, col_prod2, col_prod3, col_prod4 = st.columns([3, 2, 2, 1])
#                     with col_prod1:
#                         st.session_state.products[i]["name"] = st.text_input("Name", p["name"], key=f"po_name_{i}")
#                     with col_prod2:
#                         st.session_state.products[i]["basic"] = st.number_input("Basic (₹)", p["basic"], format="%.2f", key=f"po_basic_{i}")
#                     with col_prod3:
#                         st.session_state.products[i]["gst_percent"] = st.number_input("GST %", p["gst_percent"], format="%.1f", key=f"po_gst_{i}")
#                     with col_prod4:
#                         st.session_state.products[i]["qty"] = st.number_input("Qty", p["qty"], format="%.2f", key=f"po_qty_{i}")
#                     if st.button("Remove", key=f"po_remove_{i}", use_container_width=True):
#                         st.session_state.products.pop(i)
#                         st.rerun()

#         with col2:
#             st.subheader("Company & Tax Details")
            
#             # Company Details
#             bill_to_company = st.text_input(
#                 "Bill To",
#                 value=safe_str_state("po_bill_to_company", "CM INFOTECH"),
#                 key="po_bill_to_company_input"
#             )
#             bill_to_address = st.text_area(
#                 "Bill To Address",
#                 value=safe_str_state("po_bill_to_address", "E/402, Ganesh Glory 11, Near BSNL Office, Jagatpur Chenpur Road, Jagatpur Village, Ahmedabad - 382481"),
#                 key="po_bill_to_address_input"
#             )
#             ship_to_company = st.text_input(
#                 "Ship To",
#                 value=safe_str_state("po_ship_to_company", "CM INFOTECH"),
#                 key="po_ship_to_company_input"
#             )
#             ship_to_address = st.text_area(
#                 "Ship To Address",
#                 value=safe_str_state("po_ship_to_address", "E/402, Ganesh Glory 11, Near BSNL Office, Jagatpur Chenpur Road, Jagatpur Village, Ahmedabad - 382481"),
#                 key="po_ship_to_address_input"
#             )
#             gst_no = st.text_input(
#                 "GST No",
#                 key="po_gst_no"
#             )
#             pan_no = st.text_input(
#                 "PAN No",
#                 key="po_pan_no"
#             )
#             msme_no = st.text_input(
#                 "MSME No",
#                 key="po_msme_no"
#             )
            
#             # Terms & Authorization
#             st.subheader("Terms & Authorization")
#             payment_terms = st.text_input("Payment Terms", "30 Days from Invoice date.", key="po_payment_terms_input")
#             delivery_days = st.number_input("Delivery (Days)", min_value=1, value=2, key="po_delivery_days_input")
#             delivery_terms = st.text_input("Delivery Terms", f"Within {delivery_days} Days.", key="po_delivery_terms_input")
#             prepared_by = st.text_input("Prepared By", "Finance Department", key="po_prepared_by_input")
#             authorized_by = st.text_input("Authorized By", "CM INFOTECH", key="po_authorized_by_input")
            
#             # Preview & Generate Section under Terms & Authorization
#             st.subheader("Preview & Generate")
            
#             # Show the current PO number prominently with sales person info
#             st.info(f"**PO Number:** {st.session_state.po_number}")
#             st.info(f"**Sales Person:** {current_sales_person_info['name']} ({po_sales_person}) - {current_sales_person_info['email']}")
            
#             total_base = sum(p["basic"] * p["qty"] for p in st.session_state.products)
#             total_gst = sum(p["basic"] * p["gst_percent"] / 100 * p["qty"] for p in st.session_state.products)
#             grand_total = total_base + total_gst
#             amount_words = num2words(grand_total, to="currency", currency="INR").title()
#             st.metric("Grand Total", f"₹{grand_total:,.2f}")

#             # Use global logo
#             logo_path = global_logo_path
#             if not logo_path:
#                 st.warning("No company logo available. Please upload one in the sidebar.")
            
#             if st.button("Generate PO", type="primary", key="po_generate_button", use_container_width=True):
#                 # Calculate total from all products
#                 products_total = 0
#                 for p in st.session_state.products:
#                     gst_amt = p["basic"] * p["gst_percent"] / 100
#                     per_unit_price = p["basic"] + gst_amt
#                     total = per_unit_price * p["qty"]
#                     products_total += total

#                 # Calculate round off to make final amount whole number
#                 rounded_total = round(products_total)
#                 round_off = rounded_total - products_total

#                 # Update grand_total and amount_words with rounded amount
#                 grand_total = rounded_total
#                 amount_words = number_to_words(rounded_total)

#                 po_data = {
#                     "po_number": st.session_state.po_number,
#                     "po_date": st.session_state.po_date,
#                     "vendor_name": vendor_name,
#                     "vendor_address": vendor_address,
#                     "vendor_contact": vendor_contact,
#                     "vendor_mobile": vendor_mobile,
#                     "gst_no": gst_no,
#                     "pan_no": pan_no,
#                     "msme_no": msme_no,
#                     "bill_to_company": bill_to_company,
#                     "bill_to_address": bill_to_address,
#                     "ship_to_company": ship_to_company,
#                     "ship_to_address": ship_to_address,
#                     "end_company": end_company,
#                     "end_address": end_address,
#                     "end_person": end_person,
#                     "end_mobile": end_mobile,
#                     "end_email": end_email,
#                     "products": st.session_state.products,
#                     "grand_total": grand_total,
#                     "amount_words": amount_words,
#                     "payment_terms": payment_terms,
#                     "delivery_terms": delivery_terms,
#                     "prepared_by": prepared_by,
#                     "authorized_by": authorized_by,
#                     "company_name": st.session_state.company_name
#                 }

#                 pdf_bytes = create_po_pdf(po_data, logo_path)
#                 # Store the last PO number for sequence tracking
#                 st.session_state.last_po_number = st.session_state.po_number
                
#                 # Auto-increment for next PO
#                 if po_auto_increment:
#                     next_sequence = get_next_po_sequence()
#                     st.session_state.po_seq = next_sequence

#                 st.success("Purchase Order generated!")
#                 st.info(f"📧 Sales Person: {current_sales_person_info['name']}")
                
#                 st.download_button(
#                     "⬇ Download Purchase Order",
#                     data=pdf_bytes,
#                     file_name=f"{end_company}_{st.session_state.po_number.replace('/', '_')}.pdf",
#                     mime="application/pdf",
#                     use_container_width=True
#                 )
                
#     # --- Tab 3: Tax Invoice Generator ---
#     with tab3:
#         # Display company logo instead of text header
#         if global_logo_path and os.path.exists(global_logo_path):
#             st.image(global_logo_path, width=150)
#             st.markdown("### Tax Invoice Generator")
#         else:
#             st.header("Tax Invoice Generator")  
        
#         today = datetime.date.today()
#         current_quarter = get_current_quarter()
        
#         # Invoice Settings in sidebar for this tab
#         st.sidebar.header("Invoice Settings")
        
#         # Generate invoice number - SIMPLER LOGIC THAT WORKS WITH EXISTING COUNTER
#         def get_invoice_number():
#             if st.session_state.last_invoice_number:
#                 try:
#                     last_prefix, last_year_range, last_quarter, last_sequence = parse_invoice_number(st.session_state.last_invoice_number)
                    
#                     if last_quarter == current_quarter:
#                         next_sequence = get_next_sequence_number_invoice(st.session_state.last_invoice_number)
#                         return generate_invoice_number(next_sequence)
#                     else:
#                         return generate_invoice_number(1)
#                 except:
#                     return generate_invoice_number(st.session_state.invoice_seq)
#             else:
#                 return generate_invoice_number(st.session_state.invoice_seq)
        
#         # Initialize or update invoice number when quarter changes
#         if "current_invoice_quarter" not in st.session_state:
#             st.session_state.current_invoice_quarter = current_quarter
#             st.session_state.invoice_number = get_invoice_number()
        
#         # Update invoice number if quarter changes
#         if st.session_state.get('current_invoice_quarter', '') != current_quarter:
#             st.session_state.current_invoice_quarter = current_quarter
#             st.session_state.invoice_number = get_invoice_number()
        
#         # Display current quarter info
#         st.sidebar.info(f"**Current Quarter:** {current_quarter}")
        
#         # Show auto-generated breakdown
#         try:
#             prefix, year_range, quarter, sequence = parse_invoice_number(st.session_state.invoice_number)
#             st.sidebar.success(f"**Auto-generated Invoice Number**")
#             st.sidebar.info(f"**Format:** {year_range}/{quarter}/{sequence}")
#         except:
#             st.sidebar.warning("Could not parse invoice number")
        
#         # Editable invoice number - SIMPLER VERSION
#         st.sidebar.subheader("Invoice Number Editor")
        
#         # Parse current invoice number for editing
#         try:
#             current_prefix, current_year_range, current_q, current_seq = parse_invoice_number(st.session_state.invoice_number)
            
#             # Create editable components
#             col1, col2, col3 = st.sidebar.columns([2, 2, 1])
            
#             with col1:
#                 new_year_range = st.text_input("Year Range", value=current_year_range, key="invoice_year_edit")
            
#             with col2:
#                 new_quarter = st.text_input("Quarter", value=current_q, key="invoice_quarter_edit")
            
#             with col3:
#                 new_sequence = st.number_input("Sequence", 
#                                             min_value=1, 
#                                             value=int(current_seq), 
#                                             step=1,
#                                             key="invoice_seq_edit")
            
#             # Construct new invoice number
#             new_invoice_number = f"CMI/{new_year_range}/{new_quarter}/{new_sequence:02d}"
            
#             # Update if changed
#             if new_invoice_number != st.session_state.invoice_number:
#                 st.session_state.invoice_number = new_invoice_number
                
#         except Exception as e:
#             st.sidebar.error(f"Error parsing invoice number: {e}")
#             st.session_state.invoice_number = generate_invoice_number(st.session_state.invoice_seq)
        
#         # Display final invoice number
#         st.sidebar.code(st.session_state.invoice_number)
        
#         invoice_auto_increment = st.sidebar.checkbox("Auto-increment Sequence", value=True, key="invoice_auto_increment")
        
#         if st.sidebar.button("Reset to Auto-generate", use_container_width=True, key="invoice_reset_auto_generate"):
#             # DON'T reset the counter file - just use the next sequence
#             next_sequence = get_next_invoice_sequence()
#             st.session_state.invoice_seq = next_sequence
#             st.session_state.last_invoice_number = ""
#             st.session_state.invoice_number = generate_invoice_number(next_sequence)
#             st.sidebar.success(f"Invoice number reset to next sequence: {next_sequence}")
#             st.rerun()

#         # Rest of your invoice tab code remains the same...
#         col1, col2 = st.columns([1,1])
#         with col1:
#             st.subheader("Invoice Details")
            
#             # Show the current invoice number prominently with sales person info
#             st.info(f"**Invoice Number:** {st.session_state.invoice_number}")
#             # st.info(f"**Sales Person:** {current_sales_person_info['name']} ({invoice_sales_person}) - {current_sales_person_info['email']}")
            
#             # Use the session state invoice number
#             invoice_no = st.text_input("Invoice No", st.session_state.invoice_number, key="invoice_number_input")
#             # Rest of your code...
#             invoice_date = st.text_input("Invoice Date", datetime.date.today().strftime("%d-%m-%Y"))
#             Suppliers_Reference = st.text_input("Supplier's Reference", "NA")
#             Others_Reference = st.text_input("Other's Reference", "NA")
#             buyers_order_no = st.text_input("Buyer's Order No.", "Online")
#             buyers_order_date = st.text_input("Buyer's Order Date", datetime.date.today().strftime("%d-%m-%Y"))
#             dispatched_through = st.text_input("Dispatched Through", "Online")
            
#             # Payment Terms
#             payment_terms = st.text_input("Mode/Terms of Payment", "100% Advance with Purchase")
            
#             terms_of_delivery = st.text_input("Terms of delivery", "Within Month")
            
#             # Destination
#             destination = st.text_input("Destination", "Vadodara")
            
#             st.subheader("Seller Details")
#             vendor_name = st.text_input("Seller Name", "CM INFOTECH")
#             vendor_address = st.text_area("Seller Address", "E/402, Ganesh Glory 11, Near BSNL Office, Jagatpur, Chenpur Road, Jagatpur Village, Ahmedabad - 382481")
#             vendor_gst = st.text_input("Seller GST No.", "24ANMPP4891R1ZX")
#             vendor_msme = st.text_input("Seller MSME Registration No.", "UDYAM-GJ-01-0117646")

#         with col2:
#             st.subheader("Buyer Details")
            
#             # SIMPLE DROPDOWN LIKE QUOTATION TAB
#             # Track selection changes for Invoice Buyer
#             if 'prev_buyer_invoice' not in st.session_state:
#                 st.session_state.prev_buyer_invoice = "Select End User"
#             if 'prev_buyer_contact_invoice' not in st.session_state:
#                 st.session_state.prev_buyer_contact_invoice = ""

#             selected_enduser_invoice = st.selectbox(
#                 "Select Buyer", 
#                 options=get_enduser_dropdown_options(),
#                 key="enduser_dropdown_invoice"
#             )
            
#             # UPDATE BUYER FIELDS WHEN DROPDOWN SELECTION CHANGES - WITH CONTACT DROPDOWN
#             buyer_changed = selected_enduser_invoice != st.session_state.prev_buyer_invoice
#             if buyer_changed:
#                 st.session_state.prev_buyer_invoice = selected_enduser_invoice
#                 st.session_state.prev_buyer_contact_invoice = ""
                
#             enduser_data = END_USER_DATABASE.get(selected_enduser_invoice, {}) if selected_enduser_invoice != "Select End User" else {}
#             contacts = get_contacts_list(enduser_data)
#             contact_names = get_contact_dropdown_options(contacts)
            
#             # Contact person dropdown for invoice buyer
#             selected_buyer_contact = st.selectbox(
#                 "Select Buyer Contact",
#                 options=contact_names,
#                 key="buyer_contact_dropdown_invoice"
#             )
#             buyer_contact_changed = selected_buyer_contact != st.session_state.prev_buyer_contact_invoice

#             if buyer_changed or buyer_contact_changed:
#                 st.session_state.prev_buyer_contact_invoice = selected_buyer_contact
#                 contact_idx = contact_names.index(selected_buyer_contact) if selected_buyer_contact in contact_names else 0
                
#                 if selected_enduser_invoice != "Select End User":
#                     st.session_state.invoice_buyer_company = selected_enduser_invoice
#                     st.session_state.invoice_buyer_address = enduser_data.get("address", "")
#                     st.session_state.invoice_buyer_gst = enduser_data.get("gst_no", "")
                    
#                     if contacts and contact_idx < len(contacts):
#                         sel_contact = contacts[contact_idx]
#                         st.session_state.invoice_buyer_mobile = sel_contact.get("mobile", "")
#                         st.session_state.invoice_buyer_email = sel_contact.get("email", "")
#                     else:
#                         st.session_state.invoice_buyer_mobile = ""
#                         st.session_state.invoice_buyer_email = ""
#                 st.rerun()
            
#             # USE SESSION STATE VALUES IN TEXT INPUTS - SIMPLE LIKE QUOTATION
#             buyer_name = st.text_input(
#                 "Buyer Name",
#                 key="invoice_buyer_company"
#             )
            
#             buyer_address = st.text_area(
#                 "Buyer Address",
#                 key="invoice_buyer_address"
#             )

#             buyer_mobile = st.text_input(
#                 "Buyer mobile.",
#                 key="invoice_buyer_mobile"
#             )
#             buyer_email = st.text_input(
#                 "Buyer email.",
#                 key="invoice_buyer_email"
#             )
#             buyer_gst = st.text_input(
#                 "Buyer GST No.",
#                 key="invoice_buyer_gst"
#             )

#             st.subheader("Products")
#             items = []
#             num_items = st.number_input("Number of Products", 1, 10, 1, key="invoice_num_items")
#             for i in range(num_items):
#                 with st.expander(f"Product {i+1}", expanded=True):
#                     # Product catalog dropdown
#                     product_options = ["-- Select from Catalog --"] + list(PRODUCT_CATALOG.keys())
#                     selected_inv_product = st.selectbox(
#                         f"Select Product {i+1}",
#                         options=product_options,
#                         key=f"invoice_product_select_{i}"
#                     )
                    
#                     # Auto-fill product name and rate from catalog
#                     default_desc = "Autodesk BIM Collaborate Pro - Single-user\nCLOUD Commercial New Annual Subscription"
#                     default_rate = 36500.00
                    
#                     if selected_inv_product and selected_inv_product != "-- Select from Catalog --":
#                         catalog_entry = PRODUCT_CATALOG.get(selected_inv_product, {})
#                         default_desc = selected_inv_product
#                         default_rate = catalog_entry.get("basic", 0.0)
                    
#                     # Product description (auto-filled from catalog, editable)
#                     desc_name = st.text_area(f"Product Description {i+1}", default_desc, key=f"invoice_desc_{i}")
                    
#                     # Serial, Contract, End Date fields
#                     col_s, col_c, col_e = st.columns(3)
#                     with col_s:
#                         serial_no = st.text_input(f"Serial #", "", key=f"invoice_serial_{i}", placeholder="e.g. 575-26831580")
#                     with col_c:
#                         contract_no = st.text_input(f"Contract #", "", key=f"invoice_contract_{i}", placeholder="e.g. 110004988191")
#                     with col_e:
#                         end_date = st.text_input(f"End Date", "", key=f"invoice_enddate_{i}", placeholder="e.g. 17/04/2026")
                    
#                     # Build final description: product name + serial/contract/end date
#                     full_desc = desc_name
#                     if serial_no:
#                         full_desc += f"\nSerial #{serial_no}"
#                     if contract_no:
#                         full_desc += f"\nContract #{contract_no}"
#                     if end_date:
#                         full_desc += f"\nEnd Date: {end_date}"
                    
#                     hsn = st.text_input(f"HSN/SAC {i+1}", "997331", key=f"invoice_hsn_{i}")
#                     qty = st.number_input(f"Quantity {i+1}", 1.00, 100.00, 1.00, key=f"invoice_qty_{i}")
#                     rate = st.number_input(f"Unit Rate {i+1}", 0.00, 100000000.00, default_rate, key=f"invoice_rate_{i}")
#                     rate = round(rate, 2)
#                     items.append({"description": full_desc, "hsn": hsn, "quantity": qty, "unit_rate": rate})

#             st.subheader("Declaration")
#             declaration = st.text_area("Declaration", "IT IS HEREBY DECLARED THAT THE SOFTWARE HAS ALREADY BEEN DEDUCTED FOR TDS/WITH HOLDING TAX AND BY VIRTUE OF NOTIFICATION NO.: 21/20, SO 1323[E] DT 13/06/2012, YOU ARE EXEMPTED FROM DEDUCTING TDS ON PAYMENT/CREDIT AGAINST THIS INVOICE")
            
#             st.subheader("Company Branding")
#             st.info("Using global logo and stamp from sidebar settings")
#             logo_path = global_logo_path
#             stamp_path = global_stamp_path

#             if not logo_path:
#                 st.warning("⚠ No company logo available")
#             if not stamp_path:
#                 st.warning("⚠ No company stamp available")
            
#             st.subheader("Invoice Preview & Download")

#             if st.button("Generate Invoice", key="generate_invoice_button"):
#                 # Get the current invoice number from session state (which includes manual edits)
#                 current_invoice_no = st.session_state.invoice_number
                
#                 # Parse the manually edited invoice number to get the sequence
#                 try:
#                     prefix, year_range, quarter, sequence = parse_invoice_number(current_invoice_no)
#                     manual_sequence = int(sequence)
                    
#                     # UPDATE THE COUNTER FILE to match the manual sequence
#                     with open(INVOICE_COUNTER_FILE, 'w') as f:
#                         f.write(str(manual_sequence))
                    
#                     # Update session state to reflect the new sequence
#                     st.session_state.invoice_seq = manual_sequence
                    
#                     st.success(f"✅ Invoice sequence updated to: {manual_sequence}")
                    
#                 except Exception as e:
#                     st.error(f"Error parsing invoice number: {e}")
                
#                 # Now use the manually edited invoice number
#                 invoice_no = current_invoice_no
                
#                 # Rest of your invoice calculation code...
#                 # Calculate amounts with proper rounding like in PO generator
#                 basic_amount = round(sum(item['quantity'] * item['unit_rate'] for item in items), 2)
#                 sgst = round(basic_amount * 0.09, 2)
#                 cgst = round(basic_amount * 0.09, 2)
#                 final_amount_unrounded = basic_amount + sgst + cgst
                
#                 # ROUND TO WHOLE NUMBER LIKE PO GENERATOR
#                 final_amount = round(final_amount_unrounded)
#                 round_off = final_amount - final_amount_unrounded
                
#                 # Display calculated amounts for verification
#                 st.info(f"**Calculated Amounts:** Basic: ₹{basic_amount:.2f}, SGST: ₹{sgst:.2f}, CGST: ₹{cgst:.2f}, Final: ₹{final_amount:.2f}")
#                 if round_off != 0:
#                     st.info(f"**Round Off:** ₹{round_off:.2f}")
                
#                 # Convert to words with proper Indian currency format
#                 def convert_to_indian_currency(amount):
#                     """Convert amount to Indian currency words format"""
#                     try:
#                         # Split into rupees and paise
#                         rupees = int(amount)
#                         paise = round((amount - rupees) * 100)
                        
#                         rupees_text = num2words(rupees, to='cardinal', lang='en_IN').title()
                        
#                         if paise > 0:
#                             paise_text = num2words(paise, to='cardinal', lang='en_IN').title()
#                             return f"{rupees_text} Rupees And {paise_text} Paise Only/-"
#                         else:
#                             return f"{rupees_text} Rupees Only/-"
                            
#                     except Exception as e:
#                         return f"Amount: ₹{amount:.2f}"

#                 amount_in_words = convert_to_indian_currency(final_amount)
#                 tax_in_words = convert_to_indian_currency(round(sgst + cgst, 2))

#                 invoice_data = {
#                     "invoice": {"invoice_no": invoice_no, "date": invoice_date},
#                     "Reference": {"Suppliers_Reference": Suppliers_Reference, "Other": Others_Reference},
#                     "vendor": {"name": vendor_name, "address": vendor_address, "gst": vendor_gst, "msme": vendor_msme},
#                     "buyer": {"name": buyer_name, "address": buyer_address, "gst": buyer_gst, "mobile":buyer_mobile, "email":buyer_email},
#                     "invoice_details": {
#                         "buyers_order_no": buyers_order_no,
#                         "buyers_order_date": buyers_order_date,
#                         "dispatched_through": dispatched_through,
#                         "payment_terms": payment_terms,
#                         "terms_of_delivery": terms_of_delivery,
#                         "destination": destination
#                     },
#                     "items": items,
#                     "totals": {
#                         "basic_amount": basic_amount,
#                         "sgst": sgst,
#                         "cgst": cgst,
#                         "final_amount": final_amount,
#                         "amount_in_words": amount_in_words,
#                         "tax_in_words": tax_in_words
#                     },
#                     "declaration": declaration
#                 }

#                 pdf_file = create_invoice_pdf(invoice_data, logo_path, stamp_path)

#                 # Store the last invoice number for sequence tracking
#                 st.session_state.last_invoice_number = invoice_no
                
#                 # Auto-increment for next invoice - BUT RESPECT MANUAL SEQUENCE
#                 if invoice_auto_increment:
#                     # Get the next sequence based on the manually set sequence
#                     next_sequence = manual_sequence + 1
#                     st.session_state.invoice_seq = next_sequence
                    
#                     # Update the counter file for next time
#                     with open(INVOICE_COUNTER_FILE, 'w') as f:
#                         f.write(str(next_sequence))

#                 st.success("Invoice generated successfully!")
                
#                 st.download_button(
#                     "⬇ Download Invoice PDF",
#                     data=pdf_file,
#                     file_name=f"{buyer_name}_{invoice_date}_{invoice_no.replace('/', '_')}.pdf",
#                     mime="application/pdf",
#                     key="invoice_download_button")
                                
# # Clean up temporary files
# for path in ["github_logo.jpg", "github_stamp.jpg", "custom_logo.jpg", "custom_stamp.jpg"]:
#     if os.path.exists(path):
#         try:
#             os.remove(path)
#         except:
#             pass

# st.divider()
# st.caption("© 2025 Document Generator - CM INFOTECH")

# if __name__ == "__main__":
#     main()
