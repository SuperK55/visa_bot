from collections import defaultdict
import httpx
import time
import logging
import random
import os
from lxml import etree
import asyncio
import re
from datetime import date, timedelta
import json
import string
import sys
from typing import Dict, Tuple
import pandas as pd
import colorlog  # type: ignore
import requests  # type: ignore
import tomllib
from concurrent.futures import ProcessPoolExecutor, as_completed
from typing import List, Dict, Any, Optional
import multiprocessing
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

main_headers = {
    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,/;q=0.8,application/signed-exchange;v=b3;q=0.7',
    'Cache-Control': 'no-cache',
    'Connection': 'keep-alive',
    'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
    'Origin': 'null',
    'Pragma': 'no-cache',
    'Sec-Fetch-Dest': 'document',
    'Sec-Fetch-Mode': 'navigate',
    'Sec-Fetch-Site': 'same-origin',
    'Sec-Fetch-User': '?1',
    'Upgrade-Insecure-Requests': '1',
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.0.0 Safari/537.36',
    'sec-ch-ua': '"Google Chrome";v="129", "Not=A?Brand";v="8", "Chromium";v="129"',
    'sec-ch-ua-mobile': '?0',
    'sec-ch-ua-platform': '"Windows"',
}

user_agents = [
    # Google Chrome
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/92.0.4515.159 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/92.0.4515.159 Safari/537.36",
    "Mozilla/5.0 (Linux; Android 10; Pixel 4 XL) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/92.0.4515.159 Mobile Safari/537.36",
    # Mozilla Firefox
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:92.0) Gecko/20100101 Firefox/92.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7; rv:92.0) Gecko/20100101 Firefox/92.0",
    "Mozilla/5.0 (Android 10; Mobile; rv:92.0) Gecko/92.0 Firefox/92.0",
    # Safari
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Version/14.0.3 Safari/537.36",
    "Mozilla/5.0 (iPhone; CPU iPhone OS 14_0 like Mac OS X) AppleWebKit/537.36 (KHTML, like Gecko) Version/14.0 Mobile/15E148 Safari/537.36",
    "Mozilla/5.0 (iPad; CPU OS 14_0 like Mac OS X) AppleWebKit/537.36 (KHTML, like Gecko) Version/14.0 Mobile/15E148 Safari/537.36",
    # Microsoft Edge
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/92.0.902.67 Safari/537.36 Edge/92.0.902.67",
    "Mozilla/5.0 (Linux; Android 10; Pixel 4 XL) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/92.0.902.67 Mobile Safari/537.36 Edg/92.0.902.67",
    # Opera
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/92.0.4515.159 Safari/537.36 OPR/78.0.4093.147",
    "Mozilla/5.0 (Linux; Android 10; Pixel 4 XL) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/92.0.4515.159 Mobile Safari/537.36 OPR/65.0.3467.108954",
    # Internet Explorer
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Trident/7.0; AS; AS; .NET CLR 4.0.30319; .NET4.0E; .NET4.0C; .NET CLR 3.5.30729; .NET CLR 3.0.30729; Media Center PC 6.0; .NET4.0C; InfoPath.3) IE 11.0; Win64; x64",
    # Mobile Browsers
    "Mozilla/5.0 (Linux; Android 10; SM-G973F) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.164 Mobile Safari/537.36 SamsungBrowser/13.0",
    "Mozilla/5.0 (Linux; Android 10; SM-N970F) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.164 Mobile Safari/537.36 UCBrowser/13.2.8.1306",
]

OUTPUT_DIR = os.path.join(os.getcwd(), 'PDFs')
WORKING_DIR = os.path.dirname(os.path.abspath(sys.argv[0]))
BASE_URL = "https://pedidodevistos.mne.gov.pt"
# Global variable to store settings - will be initialized per process
scraper_settings = None

def setup_logging():
    """Setup logging for each process"""
    handler = colorlog.StreamHandler()
    formatter = colorlog.ColoredFormatter(
        fmt="%(log_color)s%(asctime)s - %(levelname)-8s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        log_colors={
            'DEBUG': 'cyan',
            'INFO': 'green',
            'WARNING': 'yellow',
            'ERROR': 'red',
            'CRITICAL': 'bold_red',
        }
    )
    handler.setFormatter(formatter)
    logger = colorlog.getLogger()
    logger.setLevel(logging.INFO)
    logger.handlers = []
    logger.addHandler(handler)
    cwd = os.getcwd()
    logger.info(f"Current working directory: {cwd}")
    return logger

def save_file(response, username):
    content_type = response.headers.get('content-type', '').lower()
    if 'text/html' in content_type:
        with open(f"Confirmation-{username}.html", 'w', encoding='utf-8') as f:
            f.write(response.text)
        print(f"HTML response saved as Confirmation-{username}.html")
    elif 'application/pdf' in content_type:
        with open(f"Confirmation-{username}.pdf", 'wb') as f:
            f.write(response.content)
        print(f"PDF response saved as Confirmation-{username}.pdf")
    else:
        with open(f"Confirmation-{username}.html", 'w', encoding='utf-8') as f:
            f.write(response.text)
        with open(f"Confirmation-{username}.pdf", 'wb') as f:
            f.write(response.content)
        print(f"Response saved as both HTML and PDF files")

class VisaRequest:
    def __init__(self, client, verification_token, user_agent, profile_data=None):
        self.base_url = "https://pedidodevistos.mne.gov.pt"
        self.lang = scraper_settings['language']
        self.client = client
        self.verification_token = verification_token
        random_chars = ''.join(random.choices(string.ascii_letters + string.digits, k=16))
        self.profile_data = profile_data
        self.form_map_file = os.path.join(WORKING_DIR, scraper_settings['second_form_json_file'])
        self.boundary = f"----WebKitFormBoundary{random_chars}"
        self.form_file_path = os.path.join(WORKING_DIR, scraper_settings['creds_file_path'])
        self.headers = {
            'Host': 'pedidodevistos.mne.gov.pt',
            'Cache-Control': 'max-age=0',
            'Sec-Ch-Ua': '"Not.A/Brand";v="99", "Chromium";v="136"',
            'Sec-Ch-Ua-Mobile': '?0',
            'Sec-Ch-Ua-Platform': '"Windows"',
            'Accept-Language': 'en-US,en;q=0.9',
            'Origin': 'https://pedidodevistos.mne.gov.pt',
            'Referer': 'https://pedidodevistos.mne.gov.pt/VistosOnline/Formulario',
            'Upgrade-Insecure-Requests': '1',
            'User-Agent': user_agent,
            'Sec-Fetch-Site': 'same-origin',
            'Sec-Fetch-Mode': 'navigate',
            'Sec-Fetch-User': '?1',
            'Sec-Fetch-Dest': 'document',
            'Accept-Encoding': 'gzip, deflate, br',
            'Priority': 'u=0, i',
            'Connection': 'keep-alive',
            'Content-Type': f'multipart/form-data; boundary={self.boundary}'
        }
        self.initial_form = {
            "lang": scraper_settings['language'],
            "nacionalidade": self.profile_data.get('current_nationality', "nationality_of_country"),
            "pais_residencia": scraper_settings['country_of_residence'],
            "tipo_passaporte": "01",
            "copia_pedido": "null",
            "cb_pais_residencia": scraper_settings['country_of_residence'],
            "cb_tipo_passaporte": "01",
            "cb_qt_dias": "SCH",
            "cb_cartao_residencia": "N",
            "cb_trab_sazonal": "O",
            "cb_motivo_estada_sch": "10",
            "cb_viaja_reune_turismo": "FAM_N",
            "tipo_visto": "C",
            "tipo_visto_desc": "SHORT STAY VISA (SCHENGEN)",
            "class_visto": "SCH",
            "cod_estada": "10",
            "id_visto_doc": "9"
        }

    def _parse_initial_form(self, form_mapping: Dict[str, tuple]) -> Dict[str, tuple]:
        fields = {
            'visa_type': ('tipo_visto', self.initial_form.get('tipo_visto')),
            'visa_type_desc': ('tipo_visto_desc', self.initial_form.get('tipo_visto_desc')),
            'days_of_stay': ('class_visto', self.initial_form.get('class_visto')),
            'visit_purpose': ('cod_estada', self.initial_form.get('cod_estada')),
            'visa_doc': ('id_visto_doc', self.initial_form.get('id_visto_doc')),
            'passport_type': ('tipo_passaporte', self.initial_form.get('tipo_passaporte')),
            'nationality': ('nacionalidade', self.initial_form.get('nacionalidade')),
            'country_of_residence': ('pais_residencia', self.initial_form.get('pais_residencia'))
        }
        form_mapping.update(fields)
        return form_mapping

    def prepare_multipart_data(self) -> bytes:
        submission_data = {
            "lang": scraper_settings['language'],
            "txtHuman": "",
            "__RequestVerificationToken": self.verification_token,
            "RGPDAccepted": "",
            "posto_representacao": "null"
        }
        form_data = self.prepare_form_data()
        form_data = {**submission_data, **form_data}
        files = self.prepare_files(form_data)
        excluded_keys = ["foto", "file1", "file2", "file3", "file4"]
        form_data = {k: v for k, v in form_data.items() if k not in excluded_keys}
        data_parts = []

        # Add form fields
        for key, value in form_data.items():
            data_parts.append(f'--{self.boundary}\r\n'.encode('utf-8'))
            data_parts.append(f'Content-Disposition: form-data; name="{key}"\r\n\r\n'.encode('utf-8'))
            data_parts.append(f'{value}\r\n'.encode('utf-8'))

        # Add files
        for field_name, (filename, content, content_type) in files.items():
            data_parts.append(f'--{self.boundary}\r\n'.encode('utf-8'))
            data_parts.append(f'Content-Disposition: form-data; name="{field_name}"; filename="{filename.split("/")[-1]}"\r\n'.encode('utf-8'))
            data_parts.append(f'Content-Type: {content_type}\r\n\r\n'.encode('utf-8'))
            data_parts.append(content)
            data_parts.append(b'\r\n')

        # Add final boundary
        data_parts.append(f'--{self.boundary}--\r\n'.encode('utf-8'))
        return b''.join(data_parts)

    def prepare_files(self, form_data) -> Dict[str, Tuple[str, bytes, str]]:
        files = {}
        photo_path = os.path.join(WORKING_DIR, "uploads", "photo.jpg")
        with open(photo_path, 'rb') as f:
            files['foto'] = (form_data['foto'], f.read(), 'image/jpeg')
        pdf_path = os.path.join(WORKING_DIR, "uploads", "attachment.pdf")
        with open(pdf_path, 'rb') as f:
            files['file1'] = (form_data['file1'].split('/')[-1], f.read(), 'application/pdf')
        empty_content = b''
        files['file2'] = ('', empty_content, 'application/octet-stream')
        files['file3'] = ('', empty_content, 'application/octet-stream')
        files['file4'] = ('', empty_content, 'application/octet-stream')
        return files

    def prepare_form_data(self) -> Dict[str, str]:
        if not os.path.exists(self.form_map_file):
            raise FileNotFoundError(f"Form mapping JSON not found: {self.form_map_file}")
        with open(self.form_map_file, "r", encoding="utf-8") as f:
            mapping_data = json.load(f)
        # Ensure mandatory fields exist even if the JSON template omitted them
        mapping_data.setdefault('consular_post', ['posto_representacao', None])

        mapping_data['surname'][1] = self.profile_data['surname']
        mapping_data['surname_at_birth'][1] = self.profile_data['surname_at_birth']
        mapping_data['first_name'][1] = self.profile_data['first_name']
        mapping_data['date_of_birth'][1] = self.profile_data['date_of_birth']
        mapping_data['gender'][1] = self.profile_data['gender']
        mapping_data['passport_number'][1] = self.profile_data['passport_number']
        mapping_data['applicant_email'][1] = self.profile_data['applicant_email']
        mapping_data['current_nationality'][1] = self.profile_data['current_nationality']
        mapping_data['consular_post'][1] = scraper_settings['consular_post_id']
        mapping_data['duration_of_stay'][1] = scraper_settings['duration_of_stay']
        mapping_data['intended_date_of_arrival'][1] = str(scraper_settings['intended_date_of_arrival']).replace('-', '/')
        mapping_data["country_of_birth"][1] = self.profile_data['current_nationality']
        mapping_data["original_nationality"][1] = self.profile_data['current_nationality']
        mapping_data["issued_by"][1] = self.profile_data['current_nationality']
        date_parts = str(scraper_settings['intended_date_of_arrival']).strip().split('/')
        days_to_stay = int(scraper_settings['duration_of_stay'])
        arrival_date = date(int(date_parts[0]), int(date_parts[1]), int(date_parts[2]))
        departure_date = arrival_date + timedelta(days=days_to_stay)
        mapping_data["intended_date_of_departure"] = ["f31", str(departure_date).replace('-', '/')]
        mapping_data["nationality"] = ["nacionalidade", self.profile_data['current_nationality']]
        mapping_data = self._parse_initial_form(mapping_data)
        form_data = {value[0]: value[1] for value in mapping_data.values()}
        return form_data

    def submit_request(self):
        url = f"{self.base_url}/VistosOnline/ScheduleController"
        data = self.prepare_multipart_data()
        response = request_with_cookie_update(self.client, method='POST', url=url, data=data, headers=self.headers)
        with open("2nd_form_response.html", 'w', encoding='utf-8') as f:
            f.write(response.text)
        return response

def _update_headers_from_response(session: httpx.Client, response: httpx.Response):
    """Update session headers with latest cookies."""
    if "set-cookie" in response.headers:
        cookie_header = "; ".join([f"{c.name}={c.value}" for c in session.cookies.jar])
        session.headers["cookie"] = cookie_header

def contains_mostrar_pdf(html):
    pattern = r'action\s*=\s*["\']MostrarPdf["\']'
    return bool(re.search(pattern, html))

def get_current_ip_simple(proxy_info: Optional[str] = None) -> Optional[str]:
    simple_services = [
        ("https://ifconfig.me/ip", "text"),
        ("https://icanhazip.com", "text"),
        ("https://api.ipify.org?format=json", "json"),
        ("https://ident.me", "text"),
        ("https://ipv4.icanhazip.com", "text")
    ]
    headers = {'User-Agent': 'curl/7.68.0', 'Accept': '*/*'}
    detected_ip = None
    for service_url, response_type in simple_services:
        try:
            logger.debug(f"Trying IP check with {service_url}")
            with httpx.Client(timeout=10.0, headers=headers) as client:
                response = client.get(service_url)
                if response.status_code == 200:
                    if response_type == "json":
                        data = response.json()
                        ip = data.get("ip", "").strip()
                    else:
                        ip = response.text.strip()
                    if ip and len(ip.split('.')) == 4:
                        octets = [int(o) for o in ip.split('.')]
                        if all(0 <= o <= 255 for o in octets):
                            logger.info(f"IP from {service_url}: {ip}")
                            if detected_ip is None:
                                detected_ip = ip
                            elif ip != detected_ip:
                                logger.info(f"IP change detected: {detected_ip} → {ip}")
                                return ip
        except Exception as e:
            logger.debug(f"{service_url} failed: {e}")
    return detected_ip or proxy_info

def test_proxy_list(proxy_list: list[str], current_ip: str) -> tuple[httpx.HTTPTransport, str]:
    while proxy_list:
        proxy_raw = random.choice(proxy_list)
        try:
            ip, port, user, pwd = proxy_raw.strip().split(":")
            proxy_url = f"http://{user}:{pwd}@{ip}:{port}"
            proxy = httpx.Proxy(proxy_url)
            transport = httpx.HTTPTransport(proxy=proxy)
            logger.info(f"Testing proxy: {ip}:{port}")
            with httpx.Client(transport=transport, timeout=10.0) as test_client:
                response = test_client.get("https://api.ipify.org")
                if response.status_code != 200:
                    raise ValueError(f"Status: {response.status_code}")
                returned_ip = response.text.strip()
                if returned_ip == current_ip:
                    raise ValueError("Proxy didn't change IP.")
                logger.info(f"[Proxy OK] New IP: {returned_ip}")
                # keep full proxy (user/pass) for Playwright
                return transport, proxy_raw
        except Exception as e:
            logger.error(f"[Proxy Failed] {proxy_raw} -> {e}")
    raise ValueError("No working proxy found that changes IP.")

def create_session(proxy_list: list[str], user_agent: str) -> tuple[httpx.Client, str]:
    current_ip = get_current_ip_simple()
    if not current_ip:
        raise ValueError("Could not determine current IP.")
    transport, proxy_raw = test_proxy_list(proxy_list, current_ip)
    headers = {"User-Agent": user_agent, **main_headers}
    logger.info(f"Using proxy: {proxy_raw}")
    session = httpx.Client(headers=headers, timeout=300, http2=True, follow_redirects=True, transport=transport)
    return session, proxy_raw

def solve_recaptcha_v2(proxy_raw: str, user_agent: str) -> str:
    CAPSOLVER_API_KEY = scraper_settings['captcha_solver_api_key']
    SITE_KEY = scraper_settings['SITE_KEY']
    PAGE_URL = 'https://pedidodevistos.mne.gov.pt/VistosOnline/Authentication.jsp'

    ip, port, proxy_user, proxy_pwd = proxy_raw.split(':')

    task_payload = {
        "clientKey": CAPSOLVER_API_KEY,
        "task": {
            "type": "ReCaptchaV2Task",
            "websiteURL": PAGE_URL,
            "websiteKey": SITE_KEY,
            "proxyType": "http",
            "proxyAddress": ip,
            "proxyPort": int(port),
            "proxyLogin": proxy_user,
            "proxyPassword": proxy_pwd,
            "userAgent": user_agent,
        }
    }

    task_response = requests.post("https://api.capsolver.com/createTask", json=task_payload).json()
    if task_response.get("errorId"):
        raise Exception(f"Task creation failed: {task_response}")
    task_id = task_response["taskId"]

    result_payload = {"clientKey": CAPSOLVER_API_KEY, "taskId": task_id}
    for _ in range(24):
        time.sleep(5)
        result = requests.post("https://api.capsolver.com/getTaskResult", json=result_payload).json()
        if result.get("status") == "ready":
            token = result["solution"]["gRecaptchaResponse"]
            print("[+] CAPTCHA solved successfully!")
            return token
        print("[*] Waiting for solution...")
    raise Exception("[-] CAPTCHA solving timed out.")

def request_with_cookie_update(session: httpx.Client, method: str, url: str, **kwargs):
    response = session.request(method, url, **kwargs, timeout=300, follow_redirects=True)
    _update_headers_from_response(session, response)
    return response

async def playwright_login(username: str, password: str, solve_recaptcha_v2, proxy_raw: str, user_agent: str):
    ip, port, proxy_user, proxy_pwd = proxy_raw.split(":")
    proxy_config = {
        "server": f"http://{ip}:{port}",
        "username": proxy_user,
        "password": proxy_pwd,
    }

    async with async_playwright() as p:
        browser = await p.chromium.launch(
            headless=True,
            proxy=proxy_config,
            args=[
                "--disable-blink-features=AutomationControlled",
            ]
        )
        context = await browser.new_context(
            user_agent=user_agent,
            locale="en-US",
            timezone_id="Europe/Lisbon",
        )

        page = await context.new_page()

        await page.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {get: () => false});
            window.chrome = window.chrome || {};
            window.chrome.runtime = window.chrome.runtime || {};
            window.chrome.app = window.chrome.app || {};
        """)

        response = await page.goto(f"{BASE_URL}/VistosOnline/Authentication.jsp", wait_until="domcontentloaded", timeout=60000)
        if not response or response.status not in (200, 302):
            raise RuntimeError(f"Navigation failed: {response.status if response else 'no response'}")

        await page.wait_for_selector('input[name="username"]', timeout=20000)

        await page.fill('input[name="username"]', username)
        await page.fill('input[name="password"]', password)

        captcha = solve_recaptcha_v2(proxy_raw, user_agent)

        # Wait until the captcha widget is rendered (captchaWidget populated)
        await page.wait_for_function(
            "window.grecaptcha && window.grecaptcha.getResponse && typeof window.captchaWidget !== 'undefined' && window.captchaWidget !== null"
        )

        # Override grecaptcha getResponse so the form submits the solved token
        await page.evaluate(
            """
            (token) => {
                const originalGetResponse = window.grecaptcha.getResponse.bind(window.grecaptcha);
                window.grecaptcha.getResponse = (widgetId) => {
                    if (typeof widgetId === 'undefined' ||
                        widgetId === window.captchaWidget ||
                        widgetId === 0) {
                        return token;
                    }
                    return originalGetResponse(widgetId);
                };
                if (window.grecaptcha.enterprise && window.grecaptcha.enterprise.getResponse) {
                    window.grecaptcha.enterprise.getResponse = window.grecaptcha.getResponse;
                }
            }
            """,
            captcha,
        )

        # Submit form
        submit_button = page.locator('#NewloginForm-d button#loginFormSubmitButton')

        await submit_button.wait_for(state='visible', timeout=10_000)
        await submit_button.click()

        await page.wait_for_load_state('networkidle')

        cookies = await context.cookies()
        vistos_sid = next((c["value"] for c in cookies if c["name"] == "Vistos_sid"), None)
        cookiesession1 = next((c["value"] for c in cookies if c["name"] == "cookiesession1"), None)

        await browser.close()
        return vistos_sid, cookiesession1

async def Login(client: httpx.Client, username: str, password: str, user_agent: str, proxy_raw: str):
    retry = 3
    while retry > 0:
        try:
            vistos_sid, cookiesession1 = await playwright_login(username, password, solve_recaptcha_v2, proxy_raw, user_agent)
            if not vistos_sid:
                print("Failed to retrieve Vistos_sid cookie.")
                retry -= 1
                continue
            client.cookies.clear()
            client.cookies.set("Vistos_sid", vistos_sid, domain="pedidodevistos.mne.gov.pt")
            client.cookies.set("cookiesession1", cookiesession1, domain="pedidodevistos.mne.gov.pt")
            client.cookies.set("user_consent", "1", domain="pedidodevistos.mne.gov.pt")

            test_response = client.get(f"{BASE_URL}/VistosOnline/", timeout=300)
            if test_response.status_code == 200:
                print("✅ Login successful — session verified!")
                return test_response, client
            else:
                print(f"⚠️ Session verification failed: {test_response.status_code}")
                retry -= 1
                time.sleep(2)
        except Exception as e:
            print(f"❌ Login error: {e}")
            retry -= 1
            time.sleep(2)
    return None

def _extract_verification_token(form_content: str, profile_data) -> str:
    tree = etree.fromstring(form_content, etree.HTMLParser())
    field_xpaths = {
        'surname': "//input[@name='f1']/@value",
        'surname_at_birth': "//input[@name='f1']/@value",
        'first_name': "//input[@name='f3']/@value",
        'date_of_birth': "//input[@name='f4']/@value",
        'gender': "//input[@name='f9']/@value",
        'passport_number': "//input[@name='f14']/@value",
        'applicant_email': "//input[@name='f0']/@value",
        'current_nationality': "//select[@name='f7sf1']/option[@selected]/@value"
    }
    for key, xpath in field_xpaths.items():
        try:
            value = tree.xpath(xpath)
            profile_data[key] = value[0].strip() if value else None
        except Exception as e:
            logger.warning(f"Failed to extract {key}: {e}")
            profile_data[key] = None
    token_xpath = "//input[@name='__RequestVerificationToken']/@value"
    token = tree.xpath(token_xpath)
    verification_token = token[0].strip() if token else None
    verification_token = None if verification_token == "" else verification_token
    return verification_token, profile_data

def fill_first_form(session: httpx.Client, profile_data, user_agent):
    url = f"{BASE_URL}/VistosOnline/Formulario"
    payload = {
        "lang": scraper_settings['language'],
        "nacionalidade": scraper_settings['nationality_of_country'],
        "pais_residencia": scraper_settings['country_of_residence'],
        "tipo_passaporte": "01",
        "copia_pedido": "null",
        "cb_pais_residencia": scraper_settings['country_of_residence'],
        "cb_tipo_passaporte": "01",
        "cb_qt_dias": "SCH",
        "cb_cartao_residencia": "N",
        "cb_trab_sazonal": "O",
        "cb_motivo_estada_sch": "10",
        "cb_viaja_reune_turismo": "FAM_N",
        "tipo_visto": "C",
        "tipo_visto_desc": "VISTO+DE+CURTA+DURAÇÃO",
        "class_visto": "SCH",
        "cod_estada": "10",
        "id_visto_doc": "36"
    }
    headers = {
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,/;q=0.8,application/signed-exchange;v=b3;q=0.7",
        "Accept-Language": "en-US,en;q=0.9,ru;q=0.8",
        "Cache-Control": "max-age=0",
        "Connection": "keep-alive",
        "Content-Type": "application/x-www-form-urlencoded",
        "DNT": "1",
        "Origin": "https://pedidodevistos.mne.gov.pt",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "same-origin",
        "Sec-Fetch-User": "?1",
        "Upgrade-Insecure-Requests": "1",
        "User-Agent": user_agent
    }
    for attempt in range(3):
        try:
            response = session.post(url, data=payload, headers=headers, timeout=300, follow_redirects=True)
            with open("file.html", 'w', encoding='utf-8') as f:
                f.write(response.text)
            if response.status_code == 200:
                token, profile_data = _extract_verification_token(response.text, profile_data)
                print(profile_data)
                print(f"Profile Data: {profile_data}")
                print("K" * 110)
                if not token:
                    print("Token is None. Retrying...")
                    continue
                print(f"Token retrieved successfully: {token}")
                return token, profile_data
            else:
                logger.warning(f"Form submission failed with status {response.status_code}. Retrying...")
        except httpx.RequestError as e:
            logger.error(f"Form request error: {e}")
        except Exception as e:
            logger.error(f"Unexpected error occurred: {e}")
        time.sleep(2 ** attempt)
    return None

def check_special_days(client: httpx.Client, id_posto, date_of_arrival, user_agent):
    url = f"https://pedidodevistos.mne.gov.pt/VistosOnline/gettime?id_posto={id_posto}"
    headers = {
        "Accept": "*/*",
        "Accept-Encoding": "gzip, deflate, br, zstd",
        "Accept-Language": "en-GB,en;q=0.9",
        "Cache-Control": "no-cache",
        "Connection": "keep-alive",
        "DNT": "1",
        "Origin": "https://pedidodevistos.mne.gov.pt",
        "Pragma": "no-cache",
        "Priority": "u=1, i",
        "Referer": f"https://pedidodevistos.mne.gov.pt/VistosOnline/Schedule.jsp?id_posto={id_posto}",
        "Sec-Fetch-Dest": "empty",
        "Sec-Fetch-Mode": "cors",
        "Sec-Fetch-Site": "same-origin",
        "User-Agent": user_agent,
        "sec-ch-ua": '"Google Chrome";v="137", "Chromium";v="137", "Not/A)Brand";v="24"',
        "sec-ch-ua-mobile": "?0",
        "sec-ch-ua-platform": '"Windows"',
    }
    # Carregar períodos ocupados diretamente de file.txt
    occupied_periods_file = os.path.join(WORKING_DIR, 'file.txt')
    if os.path.exists(occupied_periods_file):
        with open(occupied_periods_file, 'r') as f:
            match = re.search(r"periodos_ocupados='([^']+)'", f.read())
            if match:
                occupied_periods = set(match.group(1).split(','))
            else:
                occupied_periods = set()
    else:
        occupied_periods = set()
    for attempt in range(5):
        try:
            response = client.get(url, headers=headers, timeout=300)
            logger.info(f"Request to {url} returned status {response.status_code}")
            if response.status_code == 200:
                break
            elif response.status_code == 403:
                logger.error(f"403 Forbidden - Server blocked the request. Response: {response.text[:500]}")
                logger.error(f"Cookies in client: {list(client.cookies.jar)}")
                logger.error(f"Request URL: {url}")
                logger.error(f"Request headers: {headers}")
                time.sleep(2 ** attempt)
            else:
                logger.warning(f"Unexpected status code {response.status_code} for {url}")
                time.sleep(2 ** attempt)
        except httpx.RequestError as e:
            logger.warning(f"Attempt {attempt + 1} failed for {url}: {e}. Retrying...")
            time.sleep(2 ** attempt)
    else:
        logger.error(f"Failed to get data after 5 attempts for {url}")
        return None, None
    response_text = response.text
    print(f"Occupied periods================ {occupied_periods}")
    print(f"Special days================ {response.text}")
    special_days = defaultdict(lambda: defaultdict(set))
    pattern = r"SPECIAL_DAYS\[(\d{4})\]\[(\d+)\]\s*=\s*new Array\((.*?)\);"
    for year, month, days_str in re.findall(pattern, response_text):
        days = {int(day.strip("'\"")) for day in days_str.split(",") if day.strip()}
        special_days[int(year)][int(month)] = days
    custom_holidays = {date(2025, 7, 4)}
    today = date.today() + timedelta(days=1)
    date_parts = date_of_arrival.split('/')
    upper_date = date(int(date_parts[0]), int(date_parts[1]), int(date_parts[2]))
    days_before_arrival = int(scraper_settings['days_before_arrival'])
    upper_date = upper_date - timedelta(days_before_arrival)
    open_days = []
    current = today
    delta = timedelta(days=1)
    while current <= upper_date:
        y, m, d = current.year, current.month, current.day
        is_weekend = current.weekday() >= 5
        is_special = d in special_days[y].get(m, set())
        is_holiday = current in custom_holidays
        if not (is_weekend or is_special or is_holiday):
            open_days.append(current)
        current += delta
    print(f"\n✅ Available visa booking dates from {today} to {upper_date}:\n")
    for d in open_days:
        print(f" - {d.isoformat()}")
    print(f"\nTotal Open Days: {len(open_days)}")
    missing_periods = None
    date_str = None
    expected_periods = {'4', '5'} - occupied_periods  # Subtrai períodos ocupados
    print(f"expected periods============================ {expected_periods}")
    for open_day in open_days:
        date_str = open_day.strftime('%Y/%m/%d')
        api_url = f"https://pedidodevistos.mne.gov.pt/VistosOnline/getPeriodosOcupados?id_posto={id_posto}&data_agendamento={date_str}"
        for attempt in range(5):
            try:
                response = client.get(api_url, headers=headers, timeout=300)
                logger.info(f"API request for {date_str} returned status {response.status_code}")
                if response.status_code == 200:
                    match = re.search(r"periodos_ocupados='([^']+)';", response.text)
                    print(f"match=============== {match}")
                    if match:
                        occupied_periods_dynamic = set(match.group(1).split(','))
                        missing_periods = expected_periods - occupied_periods_dynamic
                        print(f"occupied_periods_dynamic=============== {occupied_periods_dynamic}")
                        print(f"missing_periods ========= {missing_periods}")
                        if missing_periods:
                            print(f"Missing periods for {date_str}: {', '.join(missing_periods)}")
                            break
                    else:
                        print(f"No periods found for {date_str}")
                else:
                    print(f"Failed to fetch data for {date_str}. Status code: {response.status_code}")
                break
            except httpx.RequestError as e:
                logger.warning(f"Attempt {attempt + 1} failed for {api_url}: {e}. Retrying...")
                time.sleep(2 ** attempt)
        if missing_periods:
            break
    return missing_periods, date_str

def send_pdf_request(client: httpx.Client, id_posto, date_str, period, username, user_agent):
    random_chars = ''.join(random.choices(string.ascii_letters + string.digits, k=16))
    boundary = f"----WebKitFormBoundary{random_chars}"
    form_data = {
        'lang': scraper_settings['language'],
        'txtHuman': '',
        'back': '',
        'f_date_c': date_str,
        'cmbPeriodo': str(period)
    }
    data_parts = []
    for key, value in form_data.items():
        data_parts.append(f'--{boundary}\r\n'.encode('utf-8'))
        data_parts.append(f'Content-Disposition: form-data; name="{key}"\r\n\r\n'.encode('utf-8'))
        data_parts.append(f'{value}\r\n'.encode('utf-8'))
    data_parts.append(f'--{boundary}--\r\n'.encode('utf-8'))
    data = b''.join(data_parts)
    print("Content-Length:", len(data))
    print(data)
    headers = {
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,/;q=0.8,application/signed-exchange;v=b3;q=0.7',
        'Accept-Language': 'fi-FI,fi;q=0.9,en-US;q=0.8,en;q=0.7',
        'Accept-Encoding': 'gzip, deflate, br, zstd',
        'Cache-Control': 'max-age=0',
        'Connection': 'keep-alive',
        'Origin': 'https://pedidodevistos.mne.gov.pt',
        'Referer': f'https://pedidodevistos.mne.gov.pt/VistosOnline/Schedule.jsp?id_posto={id_posto}',
        'Pragma': 'no-cache',
        'Priority': 'u=0, i',
        'Sec-Ch-Ua': '"Chromium";v="140", "Not/A?Brand";v="24", "Goolge Chrome";v="140"',
        'Sec-Ch-Ua-Mobile': '?0',
        'Sec-Ch-Ua-Platform': '"Windows"',
        'Sec-Fetch-Dest': 'document',
        'Sec-Fetch-Mode': 'navigate',
        'Sec-Fetch-Site': 'same-origin',
        'Sec-Fetch-User': '?1',
        'Upgrade-Insecure-Requests': '1',
        'Content-Type': f'multipart/form-data; boundary={boundary}',
        'User-Agent': user_agent,
    }
    for attempt in range(5):
        try:
            response = client.post(
                'https://pedidodevistos.mne.gov.pt/VistosOnline/SubmeterVistoCriaPDF',
                headers=headers,
                content=data,
                timeout=300,
                follow_redirects=True
            )
            print(f"Request to create PDF for {date_str} and period {period} returned status code: {response.status_code}")
            if response.status_code == 200:
                is_pdf_submitted = contains_mostrar_pdf(response.text)
                if is_pdf_submitted:
                    logger.info(f"PDF created successfully for {date_str} and period {period}.")
                    return True
                else:
                    debug_dir = os.path.join(WORKING_DIR, "debug-responses")
                    os.makedirs(debug_dir, exist_ok=True)
                    safe_date = (date_str or "unknown-date").replace('/', '-')
                    debug_filename = f"pdf-response-{safe_date}-period-{period}.html"
                    debug_path = os.path.join(debug_dir, debug_filename)
                    with open(debug_path, "w", encoding='utf-8') as f:
                        f.write(response.text)
                    logger.warning(
                        "PDF submission did not return MostrarPdf marker. "
                        f"Date: {date_str}, period: {period}, user: {username}. "
                        f"Saved full HTML to {debug_path}"
                    )
                    return False
            else:
                logger.error(f"Failed to create PDF for {date_str} and period {period}. Status code: {response.status_code}")
                print(f"Response text: {response.text[:500]}")
            time.sleep(2 ** attempt)
        except httpx.RequestError as e:
            logger.warning(f"Attempt {attempt + 1} failed for PDF request: {e}. Retrying...")
            time.sleep(2 ** attempt)
    logger.error(f"Failed to create PDF after 5 attempts for {date_str} and period {period}")
    return False

def get_pdf_request(client: httpx.Client, username, user_agent):
    url = "https://pedidodevistos.mne.gov.pt/VistosOnline/MostrarPdf?"
    headers = {
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,/;q=0.8,application/signed-exchange;v=b3;q=0.7',
        'Accept-Language': 'en-US,en;q=0.9',
        'Cache-Control': 'no-cache',
        'Pragma': 'no-cache',
        'Sec-Fetch-Dest': 'document',
        'Sec-Fetch-Mode': 'navigate',
        'Sec-Fetch-Site': 'same-origin',
        'Sec-Fetch-User': '?1',
        'Upgrade-Insecure-Requests': '1',
        'User-Agent': user_agent,
        'sec-ch-ua': '"Chromium";v="136", "Google Chrome";v="136", "Not.A/Brand";v="99"',
        'sec-ch-ua-mobile': '?0',
        'sec-ch-ua-platform': '"Windows"',
    }
    try:
        response = client.get(url, headers=headers, timeout=300)
        if response.status_code == 200:
            logger.info("Successfully fetched PDF content.")
            file_path = os.path.join(WORKING_DIR, "PDFs", f"output_{username}.pdf")
            with open(file_path, "wb") as f:
                f.write(response.content)
            with open('tesing_file.html', "w", encoding='utf-8') as f:
                f.write(response.text)
        else:
            logger.error(f"Failed to fetch PDF. Status code: {response.status_code}")
    except Exception as e:
        logger.error(f"Error in making the request: {e}")

def logout_clean_session(client: httpx.Client):
    try:
        logger.info("Logging out and cleaning up session")
        logout_url = 'https://pedidodevistos.mne.gov.pt/VistosOnline/logout'
        headers = {
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
            "Accept-Language": "en-US,en;q=0.9,ru;q=0.8",
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "DNT": "1",
            "Pragma": "no-cache",
            "sec-ch-ua-mobile": "?0",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Site": "same-origin",
            "Sec-Fetch-User": "?1",
            "Upgrade-Insecure-Requests": "1",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/138.0.0.0 Safari/537.36"
        }
        logger.debug(f"Sending logout request to {logout_url}")
        response = client.get(logout_url, headers=headers, follow_redirects=True)
        response.raise_for_status()
        logger.info("Logout successful")
    except Exception as e:
        logger.error(f"Logout failed: {e}")

async def main(username, password, proxy_list):
    try:
        data_file = os.path.join(os.getcwd(), 'second_form_mapping_2.json')
        all_periodos = {
            '1': '7-8', '2': '8-9', '3': '9-10', '4': '10-11', '5': '11-12',
            '6': '12-13', '7': '13-14', '8': '14-15', '9': '15-16', '10': '16-17',
            '11': '17-18', '12': '18-19', '13': '19-20', '14': '20-21',
        }
        user_agent = random.choice(user_agents)
        if not os.path.exists(data_file):
            logger.error("Place the Data file inside the current Directory")

        for i in range(5):
            client, proxy_raw = create_session(proxy_list, user_agent)
            if client is not None:
                break
            else:
                continue

        try:
            response = client.get("https://pedidodevistos.mne.gov.pt/VistosOnline/", headers=main_headers, timeout=300)
            if response.status_code != 200:
                logger.warning("Application Failed! It will be handled in the next batch!")
        except Exception as e:
            print(f"Error in getting the page: {e}")

        new_client = None
        for i in range(20):
            try:
                logger.info(f"Attempt {i + 1}: Attempting login...")
                login_result = await Login(client, username, password, user_agent, proxy_raw)
                if login_result is None:
                    logger.warning(f"Login attempt {i + 1} returned None, retrying...")
                    continue
                login_response, new_client = login_result
                if login_response:
                    logger.info("Login successful!")
                    break
            except TypeError as e:
                logger.error(f"Login attempt {i + 1} failed: Cannot unpack login result - {e}")
                continue
            except Exception as e:
                logger.exception(f"Login attempt {i + 1} failed with error: {e}")
        else:
            logger.error("Login failed after 20 attempts. Check credentials or website status.")
            return False

        try:
            response = new_client.get("https://pedidodevistos.mne.gov.pt/VistosOnline/", timeout=300, follow_redirects=True)
            if response.status_code != 200:
                logger.warning("Application Failed! It will be handled in the next batch!")
        except Exception as e:
            print(f"Error in getting the page: {e}")

        try:
            profile_headers = {
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,/;q=0.8,application/signed-exchange;v=b3;q=0.7',
                'Accept-Language': 'en-US,en;q=0.9',
                'Connection': 'keep-alive',
                'Origin': 'https://pedidodevistos.mne.gov.pt',
                'Referer': 'https://pedidodevistos.mne.gov.pt/VistosOnline/',
                'Sec-Fetch-Dest': 'document',
                'Sec-Fetch-Mode': 'navigate',
                'Sec-Fetch-Site': 'same-origin',
                'Sec-Fetch-User': '?1',
                'Upgrade-Insecure-Requests': '1',
                'User-Agent': user_agent,
            }
            response = new_client.get("https://pedidodevistos.mne.gov.pt/VistosOnline/profile.jsp", timeout=300, follow_redirects=True, headers=profile_headers)
            if response.status_code != 200:
                logger.warning("Application Failed! It will be handled in the next batch!")
            else:
                soup = BeautifulSoup(response.text, 'html.parser')
                selected_option = soup.select_one('select#nationality option[selected]')
                if selected_option:
                    scraper_settings['nationality_of_country'] = selected_option.get('value')
                    print(f"Updated nationality: {scraper_settings['nationality_of_country']}")
                else:
                    print("No selected nationality option found.")
        except Exception as e:
            print(f"Error in getting the page: {e}")

        time.sleep(5)
        try:
            while True:
                profile_data = {}
                verification_token, profile_data = fill_first_form(new_client, profile_data, user_agent)
                print(f"Verification Token: {verification_token}")
                print("Profile Data:", profile_data)
                if verification_token is None:
                    logger.warning("The application failed and will be processed in the next batch!")
                    continue
                else:
                    logger.info("First form filled successfully!")
                    break
        except Exception as e:
            logger.warning(f"The application failed and will be processed in the next batch!: {e}")
            return False

        time.sleep(5)
        try:
            logger.info("Submitting the second form with the verification token and profile data...")
            while True:
                second_form = VisaRequest(new_client, verification_token, user_agent, profile_data=profile_data)
                second_response = second_form.submit_request()
                if second_response.status_code in [200, 302]:
                    logger.info("Second form submitted successfully!")
                    break
                else:
                    logger.warning(f"Second form submission failed with status code: {second_response.status_code}. Retrying...")
                    time.sleep(2)
        except Exception as e:
            logger.error(f"Error occurred: {e}")
            return False

        time.sleep(2)
        try:
            ID_POSTO = scraper_settings['consular_post_id']
            arrival_date = scraper_settings['intended_date_of_arrival']
            free_periods, date_str = check_special_days(new_client, ID_POSTO, arrival_date, user_agent)
            print(f"free_periods:===================== {free_periods}")
            if free_periods:
                free_period_list = list(free_periods)
            else:
                logger.info('No free periods available')
                logout_clean_session(new_client)
                return False
        except Exception as e:
            logger.error(f"Error in getting the dates: {e}")
            return False

        try:
            while True:
                if not free_periods or not date_str:
                    logger.warning("No free periods or date found. Retrying...")
                    time.sleep(2)
                    free_periods, date_str = check_special_days(new_client, ID_POSTO, arrival_date, user_agent)
                    continue
                break
            if free_periods and date_str:
                for period in free_period_list:
                    result = send_pdf_request(new_client, ID_POSTO, date_str, period, username, user_agent)
                    if result:
                        logger.info("The PDF file generated successfully")
                        get_pdf_request(new_client, username, user_agent)
                        logout_clean_session(new_client)
                        logger.info(f'---------------------------------- ------------------------------------')
                        logger.info(f"Application successfully submitted for the user: {username} for date {date_str} at period {all_periodos[free_period_list[0]]}")
                        logger.info("All steps completed successfully!")
                        return True
                logger.warning("Tried all free periods but none succeeded.")
                logout_clean_session(new_client)
                return False
            else:
                logger.warning("No free periods or date found. Skipping PDF request.")
                logout_clean_session(new_client)
                return False
        except Exception as e:
            logger.error(f"Error in sending the PDF request: {e}")
            return False
    except Exception as e:
        logger.error(f"Error occurred: {e}")
        return False

def chunkify(lst: List[Any], n: int) -> List[List[Any]]:
    """Splits list lst into n nearly equal chunks."""
    if n <= 0:
        raise ValueError("Number of chunks must be positive")
    if not lst:
        return [[] for _ in range(n)]
    chunk_size = len(lst) // n
    remainder = len(lst) % n
    chunks = []
    start = 0
    for i in range(n):
        current_chunk_size = chunk_size + (1 if i < remainder else 0)
        chunks.append(lst[start:start + current_chunk_size])
        start += current_chunk_size
    return chunks

def worker(user_chunk: List[Dict], proxy_chunk: List[str], process_id: int,
           credentials_file_path: str, settings_dict: Dict, check_interval: int = 30) -> pd.DataFrame:
    global logger, scraper_settings
    logger = setup_logging()
    scraper_settings = settings_dict

    if not user_chunk:
        df_chunk = pd.DataFrame()
    else:
        df_chunk = pd.DataFrame(user_chunk)

    if 'status' not in df_chunk.columns:
        df_chunk['status'] = 'pending'

    logger.info(f"[Process-{process_id}] Starting continuous processing mode...")
    last_file_mtime = 0

    while True:
        try:
            try:
                current_mtime = os.path.getmtime(credentials_file_path)
                if current_mtime > last_file_mtime:
                    logger.info(f"[Process-{process_id}] Detected file changes, reloading credentials...")
                    updated_df = pd.read_csv(credentials_file_path, encoding='utf-8')
                    if 'status' not in updated_df.columns:
                        updated_df['status'] = 'False'
                    updated_df['status'] = updated_df['status'].astype(str).str.strip().str.lower()
                    total_records = len(updated_df)
                    records_per_process = total_records // 4 + (1 if total_records % 4 > 0 else 0)
                    start_idx = process_id * records_per_process
                    end_idx = min((process_id + 1) * records_per_process, total_records)
                    process_records = updated_df.iloc[start_idx:end_idx]
                    if not process_records.empty:
                        df_chunk = process_records.copy()
                        logger.info(f"[Process-{process_id}] Loaded {len(df_chunk)} records (indices {start_idx}-{end_idx-1})")
                    last_file_mtime = current_mtime
            except Exception as e:
                logger.error(f"[Process-{process_id}] Error reloading credentials file: {e}")

            if df_chunk.empty:
                logger.info(f"[Process-{process_id}] No records assigned to this process. Waiting...")
                time.sleep(check_interval)
                continue

            pending_records = df_chunk[df_chunk['status'].str.lower() != 'true']
            if pending_records.empty:
                logger.info(f"[Process-{process_id}] All {len(df_chunk)} assigned records processed! Checking for updates...")
                time.sleep(check_interval)
                continue

            logger.info(f"[Process-{process_id}] Processing {len(pending_records)} pending records (Total assigned: {len(df_chunk)})")
            records_updated = []

            for idx, row in pending_records.iterrows():
                username = row['username']
                password = row['password']
                current_status = str(row.get('status', 'pending')).strip().lower()

                if current_status == 'true':
                    continue

                logger.info(f"[Process-{process_id}] Processing user: {username}")
                max_user_attempts = 3  # Aumentado para mais retries
                user_success = False

                for attempt in range(max_user_attempts):
                    try:
                        result = asyncio.run(main(username, password, proxy_chunk))
                        if result is True:
                            df_chunk.at[idx, 'status'] = 'true'
                            records_updated.append({'username': username, 'status': 'true'})
                            logger.info(f"[Process-{process_id}] ✓ Successfully processed user: {username}")
                            user_success = True
                            break
                        else:
                            logger.warning(f"[Process-{process_id}] ✗ Attempt {attempt + 1}/{max_user_attempts} failed for user: {username}")
                            if attempt < max_user_attempts - 1:
                                wait_time = min(2 ** attempt, 60)  # Capa em 60 segundos
                                logger.info(f"[Process-{process_id}] Waiting {wait_time} seconds before retry...")
                                time.sleep(wait_time)
                    except Exception as e:
                        logger.error(f"[Process-{process_id}] Exception on attempt {attempt + 1}/{max_user_attempts} for {username}: {e}")
                        if attempt < max_user_attempts - 1:
                            wait_time = min(2 ** attempt, 60)
                            logger.info(f"[Process-{process_id}] Waiting {wait_time} seconds before retry...")
                            time.sleep(wait_time)

                if not user_success:
                    df_chunk.at[idx, 'status'] = 'failed_retry_later'
                    records_updated.append({'username': username, 'status': 'failed_retry_later'})
                    logger.warning(f"[Process-{process_id}] User {username} failed all attempts - will retry in next cycle")

            if records_updated:
                try:
                    import tempfile
                    lock_file = credentials_file_path + '.lock'
                    max_lock_attempts = 20
                    lock_acquired = False
                    for attempt in range(max_lock_attempts):
                        try:
                            with open(lock_file, 'x') as lock_f:
                                lock_f.write(f"Process-{process_id}-{os.getpid()}")
                            lock_acquired = True
                            break
                        except FileExistsError:
                            time.sleep(0.2 * (attempt + 1))
                    if not lock_acquired:
                        logger.warning(f"[Process-{process_id}] Could not acquire file lock after {max_lock_attempts} attempts")
                        continue
                    try:
                        current_df = pd.read_csv(credentials_file_path, encoding='utf-8')
                        for update in records_updated:
                            mask = current_df['username'] == update['username']
                            current_df.loc[mask, 'status'] = update['status']
                        temp_file = credentials_file_path + '.tmp'
                        current_df.to_csv(temp_file, index=False, encoding='utf-8')
                        import shutil
                        shutil.move(temp_file, credentials_file_path)
                        logger.info(f"[Process-{process_id}] Updated {len(records_updated)} records in credentials file")
                    finally:
                        try:
                            os.remove(lock_file)
                        except:
                            pass
                except Exception as e:
                    logger.error(f"[Process-{process_id}] Error updating credentials file: {e}")
                    try:
                        os.remove(lock_file)
                    except:
                        pass

            remaining_failed = len(df_chunk[df_chunk['status'].str.lower() != 'true'])
            if remaining_failed > 0:
                logger.info(f"[Process-{process_id}] Completed cycle. {remaining_failed} records still pending. Waiting {check_interval} seconds...")
                time.sleep(check_interval)

            success_count = len(df_chunk[df_chunk['status'].str.lower() == 'true'])
            total_count = len(df_chunk)
            if total_count > 0:
                logger.info(f"[Process-{process_id}] Status: {success_count}/{total_count} completed ({success_count/total_count*100:.1f}%)")

        except KeyboardInterrupt:
            logger.info(f"[Process-{process_id}] Received stop signal. Saving current progress...")
            break
        except Exception as e:
            logger.error(f"[Process-{process_id}] Unexpected error in main loop: {e}")
            logger.info(f"[Process-{process_id}] Continuing after error...")
            time.sleep(5)

    success_count = len(df_chunk[df_chunk['status'].str.lower() == 'true'])
    total_count = len(df_chunk)
    logger.info(f"[Process-{process_id}] Final Results: {success_count}/{total_count} completed")
    return df_chunk

def validate_files_and_config(working_dir: str, scraper_settings: Dict) -> tuple:
    """Validate all required files exist and load data."""
    proxies_file = os.path.join(working_dir, scraper_settings['proxy_file_path'])
    if not os.path.exists(proxies_file):
        raise FileNotFoundError(f"Proxy file {scraper_settings['proxy_file_path']} not found.")
    with open(proxies_file, "r") as f:
        proxy_list = [line.strip() for line in f if line.strip()]
    if not proxy_list:
        raise ValueError("No proxies found in the proxy file.")

    credentials_file = os.path.join(working_dir, scraper_settings['creds_file_path'])
    if not os.path.exists(credentials_file):
        raise FileNotFoundError(f"Credentials file {scraper_settings['creds_file_path']} not found.")
    try:
        df = pd.read_csv(credentials_file, encoding='utf-8')
    except Exception as e:
        raise ValueError(f"Error reading credentials file: {e}")

    required_columns = ['username', 'password']
    missing_columns = [col for col in required_columns if col not in df.columns]
    if missing_columns:
        raise ValueError(f"Missing required columns in credentials file: {missing_columns}")

    if 'status' not in df.columns:
        df['status'] = 'False'
    df['status'] = df['status'].astype(str).str.strip().str.lower()
    return proxy_list, df, credentials_file

def merge_results(original_df: pd.DataFrame, result_chunks: List[pd.DataFrame]) -> pd.DataFrame:
    if not result_chunks:
        return original_df
    updated_df = pd.concat(result_chunks, ignore_index=True)
    status_mapping = dict(zip(updated_df['username'], updated_df['status']))
    for idx, row in original_df.iterrows():
        username = row['username']
        if username in status_mapping:
            original_df.at[idx, 'status'] = status_mapping[username]
    return original_df

def main_execution_continuous():
    global logger, scraper_settings
    logger = setup_logging()
    logger.info("""
    🚀 CONTINUOUS VISA APPOINTMENT SCRAPER (MULTIPROCESSING) 🚀
    This enhanced version runs continuously with multiprocessing and will:
    - NEVER STOP until ALL records are processed successfully
    - Automatically detect and process new records added to the CSV
    - Retry failed records indefinitely until they succeed
    - Handle file updates in real-time
    - Maintain parallel processing across multiple processes for maximum speed
    Press Ctrl+C to stop gracefully.
    """)
    try:
        multiprocessing.freeze_support()
        logger.info(f"Starting Continuous Visa Scraper in directory: {WORKING_DIR}")
        setting_file_path = os.path.join(WORKING_DIR, 'config1.toml')
        if not os.path.exists(setting_file_path):
            raise FileNotFoundError("The config1.toml file is missing")
        with open(setting_file_path, 'rb') as f:
            scraper_settings = tomllib.load(f)
        output_dir = os.path.join(WORKING_DIR, OUTPUT_DIR)
        if not os.path.exists(output_dir):
            os.makedirs(output_dir)
            logger.info(f"Created output directory: {output_dir}")
        proxy_list, df, credentials_file = validate_files_and_config(WORKING_DIR, scraper_settings)
        logger.info(f"Found {len(df)} total users in credentials file")
        max_workers = min(8, multiprocessing.cpu_count() * 2)
        logger.info(f"Using {max_workers} processes for continuous parallel processing")
        proxy_chunks = chunkify(proxy_list, max_workers)
        logger.info("🔄 Starting continuous processing mode with multiprocessing...")
        user_chunks = [[] for _ in range(max_workers)]
        with ProcessPoolExecutor(max_workers=max_workers) as executor:
            future_to_process = {executor.submit(worker, uc, pc, i, credentials_file, scraper_settings, 30): i
                                for i, (uc, pc) in enumerate(zip(user_chunks, proxy_chunks))}
            logger.info("✅ All worker processes started in continuous mode")
            try:
                for future in as_completed(future_to_process):
                    process_id = future_to_process[future]
                    try:
                        result = future.result()
                        logger.info(f"Process {process_id} completed")
                    except Exception as e:
                        logger.error(f"Process {process_id} failed with error: {e}")
                        logger.info(f"Restarting process {process_id}...")
                        new_future = executor.submit(worker, user_chunks[process_id], proxy_chunks[process_id], process_id,
                                                    credentials_file, scraper_settings, 30)
                        future_to_process[new_future] = process_id
            except KeyboardInterrupt:
                logger.info("🛑 Received shutdown signal. Stopping all processes...")
        logger.info("🏁 Continuous processing stopped")
    except FileNotFoundError as e:
        logger.critical(f"Required file not found: {e}")
        return 1
    except ValueError as e:
        logger.critical(f"Configuration or data error: {e}")
        return 1
    except Exception as e:
        logger.critical(f"🚨 Unhandled exception occurred: {e}", exc_info=True)
        return 1
    return 0

if __name__ == "__main__":
    multiprocessing.set_start_method('spawn', force=True)
    exit_code = main_execution_continuous()
    exit(exit_code)