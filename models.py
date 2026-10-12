import hashlib
import re
from dataclasses import dataclass, field

@dataclass
class Job :
    title : str
    company : str 
    location : str 
    remote : bool
    description : str 
    url : str
    source : str
    posted_at : str=""
    employment_type : str =""

    @property
    def uid(self) -> str:
        key =re.sub(r"\W+", "", f"{self.title}|{self.company}".lower())

        return hashlib.md5(key.encode()).hexdigest()

    @property
    def text(self) -> str :
        return f"{self.title}. {self.description}"

@dataclass
class SearchProfile : 
    titles : list[str]
    skills : list[str] = field(default_factory=list)
    location: str = ""
    remote_only: bool = False
    employment_type = str =""
    preferences = str = ""
    country: str =""

@dataclass
class SearchProfile:
    """What the user wants. The LLM fills this from the chat."""
    titles: list[str]
    skills: list[str] = field(default_factory=list)
    location: str = ""
    country: str = ""           # 2-letter code: "gb", "fr", "de"... empty = US
    remote_only: bool = False
    employment_type: str = ""   # FULLTIME, PARTTIME, CONTRACTOR, INTERN
    preferences: str = ""