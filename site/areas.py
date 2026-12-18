"""Which part of Queensland a suburb or postcode is in, so an owner can be
matched with the repairers who cover it. No network: a postcode settles it, and
a town or suburb name is looked up below. Names shared with a well known place
in another state (Newport, Paddington) are left out on purpose, so the order
form asks for the postcode instead of guessing.
"""

import re

# name: (postcode ranges, places, other words a repairer may use for it)
REGIONS = {
    "Brisbane north": (
        [(4000, 4018), (4030, 4061)],
        "aspley, albany creek, arana hills, bald hills, banyo, boondall, bracken ridge, bridgeman downs, brookside, "
        "carseldine, chermside, clayfield, deagon, eatons hill, enoggera, everton hills, everton park, ferny grove, "
        "ferny hills, fitzgibbon, fortitude valley, geebung, hendra, kedron, kelvin grove, "
        "keperra, lutwyche, mcdowall, mitchelton, new farm, newmarket, northgate, nudgee, nundah, pinkenba, "
        "sandgate, shorncliffe, stafford, taigum, teneriffe, the gap, toombul, wavell heights, wilston, "
        "wooloowin, zillmere",
        "brisbane north, north brisbane, northside, north side"),
    "Brisbane south": (
        [(4000, 4000), (4064, 4123), (4151, 4156), (4169, 4179)],
        "acacia ridge, algester, annerley, bellbowrie, belmont, bulimba, calamvale, camp hill, cannon hill, capalaba west, "
        "carindale, chandler, chapel hill, chelmer, coopers plains, coorparoo, corinda, darra, durack, eight mile plains, "
        "fig tree pocket, graceville, greenslopes, gumdale, hemmant, holland park, inala, indooroopilly, jindalee, "
        "kangaroo point, karawatha, kenmore, kuraby, lota, lytton, macgregor, manly west, "
        "moggill, moorooka, morningside, mount gravatt, mount ommaney, murarrie, nathan, oxley, parkinson, pallara, "
        "pullenvale, richlands, riverhills, robertson, rocklea, runcorn, seventeen mile rocks, sherwood, "
        "sinnamon park, st lucia, stretton, sumner, sunnybank, taringa, tarragindi, tennyson, tingalpa, toowong, "
        "upper mount gravatt, wacol, wishart, woolloongabba, wynnum, yeerongpilly, yeronga, brookfield, forest lake",
        "brisbane south, south brisbane, southside, south side, brisbane west, western suburbs, bayside"),
    "Redlands": (
        [(4157, 4165), (4183, 4184)],
        "alexandra hills, birkdale, capalaba, cleveland, mount cotton, ormiston, redland bay, russell island, "
        "macleay island, sheldon, thorneside, thornlands, victoria point, wellington point, dunwich, point lookout, amity",
        "redlands, redland, redland city, bayside"),
    "Moreton Bay": (
        [(4019, 4022), (4500, 4512), (4514, 4516), (4520, 4521)],
        "banksia beach, beachmere, bellara, bongaree, bray park, bribie island, bribie, burpengary, caboolture, "
        "cashmere, clontarf, dakabin, dayboro, deception bay, donnybrook, elimbah, griffin, joyner, kallangur, kilcoy, "
        "kippa ring, kurwongbah, lawnton, mango hill, margate, morayfield, mount nebo, murrumba downs, narangba, "
        "ningi, north lakes, petrie, redcliffe, rothwell, samford, samford valley, sandstone point, scarborough, "
        "strathpine, toorbul, upper caboolture, wamuran, warner, welsby, woodford, woody point, woorim, d aguilar, "
        "mount glorious, mount mee",
        "moreton bay, moreton, moreton bay region"),
    "Sunshine Coast": (
        [(4517, 4519), (4550, 4569), (4571, 4575)],
        "alexandra headland, aroona, baringa, beerburrum, beerwah, birtinya, bli bli, bokarina, boreen point, buderim, "
        "caloundra, castaways beach, conondale, coolum, coolum beach, cooran, cooroibah, cooroy, cootharaba, currimundi, "
        "diddillibah, doonan, dicky beach, eudlo, eumundi, forest glen, glass house mountains, glenview, golden beach, "
        "kawana, kawana waters, kenilworth, kiels mountain, kin kin, kings beach, kuluin, kunda park, landsborough, "
        "maleny, mapleton, marcoola, marcus beach, maroochydore, maroochy river, meridan plains, minyama, moffat beach, "
        "montville, mooloolaba, mooloolah, mooloolah valley, mount coolum, mountain creek, mudjimba, nambour, ninderry, "
        "nirimba, noosa, noosa heads, noosaville, pacific paradise, palmview, palmwoods, parrearra, peachester, "
        "pelican waters, peregian, peregian beach, peregian springs, pomona, rosemount, shelly beach, sippy downs, "
        "sunrise beach, sunshine beach, tanawha, teewah, tewantin, tinbeerwah, twin waters, valdora, verrierdale, "
        "warana, weyba downs, witta, wurtulla, woombye, yandina, yandina creek, yaroomba, chevallum, crohamhurst, "
        "bald knob, buddina, battery hill, little mountain, bells creek, burnside, flaxton, coes creek",
        "sunshine coast, suncoast, noosa shire"),
    "Gympie": (
        [(4570, 4570), (4580, 4581), (4600, 4601)],
        "gympie, tin can bay, rainbow beach, cooloola cove, kilkivan, goomeri, imbil, amamoor, kandanga, curra, gunalda, "
        "theebine, traveston, widgee, inskip",
        "cooloola, mary valley"),
    "Gold Coast": (
        [(4208, 4230), (4270, 4272), (2485, 2490)],
        "advancetown, arundel, ashmore, austinville, benowa, biggera waters, bilinga, broadbeach, broadbeach waters, "
        "bundall, burleigh, burleigh heads, burleigh waters, carrara, clear island waters, coolangatta, coombabah, "
        "coomera, currumbin, currumbin valley, currumbin waters, elanora, gaven, gilston, helensvale, highland park, "
        "hollywell, hope island, jacobs well, kirra, labrador, main beach, maudsland, mermaid beach, mermaid waters, "
        "merrimac, miami, molendinar, mudgeeraba, nerang, nobby beach, ormeau, ormeau hills, oxenford, pacific pines, "
        "paradise point, parkwood, pimpama, reedy creek, robina, runaway bay, sanctuary cove, "
        "southport, springbrook, steiglitz, stapylton, surfers paradise, tallai, tallebudgera, tallebudgera valley, "
        "tamborine mountain, mount tamborine, north tamborine, tugun, upper coomera, varsity lakes, willow vale, "
        "wongawallan, worongary, woongoolba, tweed heads, tweed heads south, banora point, kingscliff, chinderah, "
        "murwillumbah, terranora, cabarita beach, pottsville, bonogin, numinbah valley, natural bridge",
        "gold coast, gold coast hinterland, tweed, tweed coast, northern rivers"),
    "Logan": (
        [(4114, 4114), (4118, 4119), (4123, 4133), (4205, 4207)],
        "bahrs scrub, bannockburn, beenleigh, berrinba, bethania, boronia heights, browns plains, buccan, carbrook, "
        "cedar creek, cedar grove, chambers flat, cornubia, crestmead, daisy hill, eagleby, edens landing, flagstone, "
        "forestdale, greenbank, heritage park, hillcrest, holmview, jimboomba, logan central, logan reserve, "
        "logan village, loganholme, loganlea, marsden, meadowbrook, munruben, north maclean, park ridge, regents park, "
        "rochedale south, shailer park, slacks creek, south maclean, springwood, tanah merah, underwood, undullah, "
        "waterford, waterford west, windaroo, wolffdene, woodridge, yarrabilba, yatala, mount warren park, new beith, "
        "hillcrest, kagaru, stockleigh, tamborine",
        "logan, logan city"),
    "Scenic Rim": (
        [(4275, 4275), (4280, 4287), (4309, 4310)],
        "beaudesert, boonah, kalbar, aratula, canungra, rathdowney, kooralbyn, gleneagle, harrisville, peak crossing, "
        "roadvale, warrill view, beechmont, laravale, tamrookum, maroon, mount alford, moogerah, lamington",
        "scenic rim, fassifern"),
    "Ipswich": (
        [(4076, 4078), (4300, 4306), (4340, 4340), (4346, 4346)],
        "amberley, augustine heights, barellan point, basin pocket, bellbird park, blackstone, booval, brassall, bundamba, "
        "camira, carole park, churchill, chuwar, collingwood park, deebing heights, dinmore, east ipswich, eastern heights, "
        "ebbw vale, ebenezer, flinders view, gailes, goodna, ipswich, karalee, karana downs, leichhardt, marburg, "
        "mount crosby, mutdapilly, north booval, north ipswich, one mile, pine mountain, purga, raceview, redbank, "
        "redbank plains, ripley, riverview, rosewood, sadliers crossing, silkstone, south ripley, spring mountain, "
        "springfield, springfield central, springfield lakes, swanbank, thagoona, tivoli, walloon, west ipswich, "
        "white rock, willowbank, woodend, wulkuraka, yamanto, fernvale",
        "ipswich city, west moreton"),
    "Lockyer Valley": (
        [(4341, 4345), (4347, 4347)],
        "gatton, laidley, plainland, forest hill, grantham, helidon, hatton vale, withcott, murphys creek, regency downs, "
        "kensington grove, lockyer waters, brightview, summerholm, glenore grove, mulgowie, lowood, lake clarendon",
        "lockyer, lockyer valley"),
    "Somerset": (
        [(4311, 4313)],
        "esk, toogoolawah, coominya, lowood, linville, somerset dam, wivenhoe, harlin, crossdale, tarampa",
        "somerset, somerset region, brisbane valley"),
    "Toowoomba": (
        [(4350, 4365), (4400, 4405)],
        "toowoomba, highfields, oakey, pittsworth, crows nest, cambooya, westbrook, wyreema, gowrie junction, kingsthorpe, "
        "millmerran, goombungee, cabarlah, dalby, jondaryan, greenmount, harlaxton, rangeville, "
        "drayton, wilsonton, glenvale, harristown, darling heights, cooyar, yarraman",
        "toowoomba region, darling downs"),
    "Southern Downs": (
        [(4370, 4385)],
        "warwick, stanthorpe, allora, killarney, ballandean, wallangarra, glen aplin, applethorpe, inglewood, "
        "leyburn, yangan, dalveen, thulimbah, goondiwindi",
        "southern downs, granite belt, darling downs"),
    "Fraser Coast": (
        [(4620, 4620), (4650, 4659), (4662, 4662)],
        "hervey bay, maryborough, pialba, urangan, scarness, burrum heads, torbanlea, toogoom, "
        "river heads, craignish, dundowran, eli waters, kawungan, urraween, point vernon, booral, poona, tiaro, "
        "maaroom, tinana, susan river",
        "fraser coast, hervey, wide bay"),
    "Bundaberg": (
        [(4660, 4661), (4663, 4671), (4673, 4674)],
        "bundaberg, bargara, burnett heads, moore park beach, elliott heads, childers, woodgate, gin gin, innes park, "
        "coral cove, kalkie, avenell heights, kepnock, millbank, svensson heights, thabeban, norville, "
        "walkervale, burnett downs, branyan, agnes water, seventeen seventy, gooburrum, woodgate beach, buxton",
        "bundaberg region, wide bay"),
}
_WIDE = {
    "brisbane": {"Brisbane north", "Brisbane south"},
    "greater brisbane": {"Brisbane north", "Brisbane south", "Redlands", "Moreton Bay", "Logan", "Ipswich"},
    "south east queensland": {"Brisbane north", "Brisbane south", "Redlands", "Moreton Bay", "Sunshine Coast",
                              "Gold Coast", "Logan", "Scenic Rim", "Ipswich", "Lockyer Valley", "Somerset"},
}
_WIDE["seq"] = _WIDE["southeast queensland"] = _WIDE["south east qld"] = _WIDE["south east queensland"]
_TWEED = {"tweed heads", "tweed heads south", "banora point", "kingscliff", "chinderah", "murwillumbah",
          "terranora", "cabarita beach", "pottsville", "tweed"}

_PLACES = {}
for _r, (_, _towns, _words) in REGIONS.items():
    for _p in (_towns + ", " + _words).split(", "):
        _PLACES.setdefault(_p.strip(), set()).add(_r)
for _p, _rs in _WIDE.items():
    _PLACES.setdefault(_p, set()).update(_rs)
_FIND = re.compile(r"\b(%s)\b" % "|".join(re.escape(p) for p in sorted(_PLACES, key=len, reverse=True)))


def plain(text):
    t = re.sub(r"[^a-z0-9 ]", " ", (text or "").lower())
    t = re.sub(r"\bmt\b", "mount", t)
    return " ".join(t.split())


def postcode_of(*texts):
    """The first Australian postcode in any of these, or ""."""
    for t in texts:
        m = re.search(r"(?<!\d)(0[289]\d\d|[1-9]\d{3})(?!\d)", t or "")
        if m:
            return m.group(1)
    return ""


def regions_in(text):
    """Every region named in a repairer's own description of the area they cover."""
    found = set()
    for m in _FIND.finditer(plain(text)):
        found |= _PLACES[m.group(1)]
    for code in re.findall(r"(?<!\d)\d{4}(?!\d)", text or ""):
        found |= by_postcode(code)
    return found


def by_postcode(code):
    n = int(code)
    return {r for r, (ranges, _, _) in REGIONS.items() if any(a <= n <= b for a, b in ranges)}


def locate(suburb, postcode=""):
    """The regions a van's location is in: a set (empty when it's somewhere we don't
    list, so nobody covers it), or None when we can't tell from what was typed."""
    code = postcode_of(postcode, suburb)
    if code:
        return by_postcode(code)
    t = plain(suburb)
    state = re.search(r"\b(nsw|vic|tas|sa|wa|act|nt|victoria|new south wales|tasmania|south australia|western australia)$", t)
    if state:
        t = t[:state.start()].strip()
    t = re.sub(r"\b(qld|queensland)$", "", t).strip()
    m = _PLACES.get(t)
    hit = t if m else next((x.group(1) for x in _FIND.finditer(t)), "")
    if state and hit not in _TWEED:
        return set()
    return set(_PLACES[hit]) if hit else None


def covers(area, suburb, postcode=""):
    """Whether a repairer whose area is `area` covers this place. None: can't tell."""
    place = locate(suburb, postcode)
    if place and place & regions_in(area):
        return True
    name = re.sub(r"\s*\b(\d{4}|qld)\b", "", plain(suburb)).strip()
    if name and re.search(r"\b%s\b" % re.escape(name), plain(area)):
        return True
    return None if place is None else False
