import re
import urllib.parse

from bs4 import BeautifulSoup

from apksearch.sites import USER_AGENT, curl, requests


class AppTeka:
    """
    This class provides methods to search for an APK on AppTeka based on package name,
    and to find available versions and their download links for a given APK link.

    The app info API is preferred, with the website scrape kept as a fallback.

    Parameters:
        pkg_name (str): The package name of the APK to search for.

    Attributes:
        pkg_name (str): The package name of the APK to search for.
        base_url (str): The base URL of the AppTeka website.
        search_url (str): The URL used to search for APKs on AppTeka.
        api_url (str): The URL of the AppTeka app info API endpoint.
        api_headers (dict): The headers used for app info API requests.
        headers (dict): The headers used for making HTTP requests.
        session (requests.Session): The session object used for making HTTP requests.

    Methods:
        _fetch_app_info() -> dict | None:
            Fetches the app details from the AppTeka API.

        search_apk(version) -> None | tuple[str, str]:
            Searches for an APK on AppTeka based on the package name and version.
            Returns a tuple containing the APK name and download link if found, otherwise None.
    """

    def __init__(self, pkg_name: str):
        self.pkg_name = pkg_name
        self.base_url = "https://appteka.store"
        self.search_url = self.base_url + "/search?q="
        self.api_url = self.base_url + "/api/1/app/info"
        self.api_headers = {
            "accept": "application/json",
            "user-agent": USER_AGENT,
        }
        self.headers = {
            "accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
            "accept-language": "en-US,en;q=0.9,en-IN;q=0.8",
            "cache-control": "no-cache",
            "dnt": "1",
            "connection": "keep-alive",
            "pragma": "no-cache",
            "referer": "https://appteka.store/",
            "sec-ch-ua": '"Microsoft Edge";v="131", "Chromium";v="131", "Not_A Brand";v="24"',
            "sec-ch-ua-mobile": "?0",
            "sec-ch-ua-platform": '"Windows"',
            "sec-fetch-dest": "document",
            "sec-fetch-mode": "navigate",
            "sec-fetch-site": "same-origin",
            "sec-fetch-user": "?1",
            "upgrade-insecure-requests": "1",
            "user-agent": USER_AGENT,
        }
        self.session = requests.Session()
        self._app_info = None

    def _fetch_app_info(self) -> dict | None:
        """
        Fetches the app details from the AppTeka API.

        Returns:
            dict: The app details if the API call succeeds and the package matches.
            None: If the API call fails or the package is not found.
        """
        if self._app_info is None:
            self._app_info = False
            kwargs = {
                "headers": self.api_headers,
                "params": {"package": self.pkg_name, "locale": "en"},
            }
            if curl:
                kwargs["impersonate"] = "chrome"
            try:
                response: requests.Response = self.session.get(self.api_url, **kwargs)
                if response.status_code == 200:
                    data = response.json()
                    info = data.get("result", {}).get("info", {})
                    if (
                        data.get("status") == 200
                        and info.get("package") == self.pkg_name
                    ):
                        self._app_info = data["result"]
            except (requests.exceptions.RequestException, ValueError):
                pass
        return self._app_info or None

    def search_apk(self, version: str | None = None) -> None | tuple[str, str | None]:
        """
        Searches for the APK on AppTeka and returns the title and link if found.
        The app info API is preferred, with the website scrape as a fallback.

        Parameters:
           version (str, optional): The version of the APK to search for.

        Returns:
            None: If no matching APK is found.
            tuple[str, str]: A tuple containing the title and link of the matching APK if found.
        """
        details = self._fetch_app_info()
        if details:
            info = details.get("info", {})
            apk_title = info.get("label") or self.pkg_name
            if version:
                for app_version in details.get("versions") or []:
                    if app_version.get("ver_name") == version:
                        apk_link = f"{self.base_url}/app/{app_version['app_id']}"
                        return apk_title, apk_link
                if info.get("ver_name") == version:
                    return apk_title, details.get("url")
                return apk_title, None
            return apk_title, details.get("url")

        pkg_name = self.pkg_name
        url = self.search_url + pkg_name
        response: requests.Response = self.session.get(url, headers=self.headers)
        soup = BeautifulSoup(response.text, "html.parser")

        seen_links = set()
        for a in soup.find_all("a", href=True):
            href = a["href"].split("?")[0]
            if href.startswith("/app/") and href not in seen_links:
                seen_links.add(href)
                apk_link = urllib.parse.urljoin(self.base_url, href)
                new_response: requests.Response = self.session.get(
                    apk_link, headers=self.headers
                )
                new_soup = BeautifulSoup(new_response.text, "html.parser")

                package_name = None
                for dt in new_soup.find_all("dt"):
                    if dt.text.strip().lower() == "package":
                        dd = dt.find_next_sibling("dd")
                        if dd:
                            package_name = dd.text.strip()
                            break

                if package_name == pkg_name:
                    h1 = new_soup.find("h1")
                    apk_title = h1.text.strip() if h1 else pkg_name

                    if version:
                        # Check current version on page
                        for dt in new_soup.find_all("dt"):
                            if dt.text.strip().lower() == "version":
                                dd = dt.find_next_sibling("dd")
                                if dd and dd.text.strip().split()[0] == version:
                                    return apk_title, apk_link

                        # Check HTML version links in other versions section
                        for va in new_soup.find_all("a", href=True):
                            if va["href"].startswith("/app/") and "v" in va.text:
                                ver_text = va.text.strip().lstrip("v").strip()
                                if ver_text == version:
                                    return (
                                        apk_title,
                                        urllib.parse.urljoin(
                                            self.base_url, va["href"].split("?")[0]
                                        ),
                                    )

                        # Check versions embedded in page JSON script
                        matches = re.findall(
                            r'app_id\\*":\\*"([^\\"]+)\\*",\\*"ver_name\\*":\\*"([^\\"]+)\\*"',
                            new_response.text,
                        )
                        for app_id, ver_name in matches:
                            if ver_name == version:
                                return apk_title, f"{self.base_url}/apps/{app_id}"

                        return apk_title, None
                    else:
                        return apk_title, apk_link

        return None
