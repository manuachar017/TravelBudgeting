# Uber Receipt Generator

## Overview

This is a Flask web application that generates PDF receipts mimicking Uber ride receipts. The system processes ride data (likely from CSV/Excel files) and generates realistic-looking Uber receipts with proper formatting, styling, and trip details. The application uses WeasyPrint for PDF generation and Jinja2 templating for dynamic content rendering.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

### Web Framework
- **Flask**: Lightweight Python web framework chosen for its simplicity and rapid development capabilities
- **Template Rendering**: Uses Jinja2 templating engine for dynamic HTML generation with receipt data
- **Static Serving**: Built-in Flask capabilities for serving generated PDF files

### PDF Generation Pipeline
- **HTML Template**: Single comprehensive receipt template with embedded CSS styling
- **WeasyPrint**: HTML-to-PDF conversion engine that maintains precise styling and layout
- **Temporary File Handling**: Uses Python's tempfile module for secure temporary PDF storage
- **Base64 Encoding**: Supports encoding for potential data transfer scenarios

### Data Processing
- **Pandas Integration**: For handling structured ride data from CSV/Excel files
- **Dynamic Content**: Template variables for customizing receipts with actual trip data
- **Date/Time Formatting**: Custom formatting for ride timestamps and duration calculations

### Styling and Design
- **CSS-in-HTML**: Embedded stylesheet mimicking Uber's visual branding
- **Responsive Layout**: Proper spacing and alignment for receipt formatting
- **Brand Elements**: Uber logo, color scheme, and typography matching

### Session Management
- **Secret Key**: Configurable session secret with environment variable fallback
- **Development Mode**: Debug mode enabled for development environment

## External Dependencies

### Python Libraries
- **Flask**: Web application framework
- **Pandas**: Data manipulation and analysis
- **Jinja2**: Template engine for HTML generation
- **WeasyPrint**: HTML/CSS to PDF converter
- **openpyxl**: Excel file processing support

### System Requirements
- **Python Runtime**: Python 3.x environment
- **WeasyPrint Dependencies**: Requires system-level libraries for PDF rendering
- **File System Access**: Temporary file creation and management capabilities

### Environment Configuration
- **SESSION_SECRET**: Environment variable for Flask session security
- **Port Configuration**: Runs on port 5000 with host binding to 0.0.0.0