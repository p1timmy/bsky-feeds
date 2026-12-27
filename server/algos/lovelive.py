import logging
import re

from atproto_client import models
from click import style

from server import config
from server.logger import log_post
from server.post_utils import PostRecordType, get_post_texts, post_has_media_embeds

logger = logging.getLogger(__name__)

LOVELIVE_NAME_EN_RE = re.compile(r"love ?live(rs?|e{2,19}\b)?", re.IGNORECASE)
LOVELIVE_RE = re.compile(
    # "Love Live" + other related words
    r"(?<!@)love([^\S\r\n]live([^\S\r\n]|[!:])+|live([^\S\r\n]|[!:])*)("
    r"(9|15)th|"
    r"a(cc((oun)?ts?|s)|(d|fter school|rcade|u)\b|ll[ -]stars|pps?\b|n(d idol|ime))|"
    r"tribute album|"
    r"b(adges?\b|irthdays?|lue ?bird|ooks\b)|"
    r"c(anon|yber|(d|osplay|haracter)s?)|(\w+ ){,2}collab|"
    r"d(a(nce(s| groups?)|ys?)|oujin|rama\b)|"
    r"heardle|"
    r"e(n(ding\b)?|pisodes?|ra|tc|ver)\b|"
    r"f(a(n(art|dom|s)?|vorites)\b|(anf)?ics?\b|es ?2?\b|i(gur(in)?es?|nals)|ranchise)|"
    r"g(ang\b|i(f|rls?)|lobal|rid)\b|(rhythm )?game\b|"
    r"ha([ds]\b|su)|"
    r"i(ce cream|dols?|n (general|the first\b))|"
    r"jumpscare|"
    r"l(ieder|ovelive\b)|"
    r"m(aybe|e(mes?|ntion(ed)?|rch(andise)?|troidvania)|o(ots|vies?)|vs?)\b|"
    r"n(esoberis?|i(ji(gasaki)?|ght\b))|"
    r"o(c(g|s?\b)|mf?g|omf(ie)?s?|p\b|s(his?|t)|taku|utfits?|va\b)|"
    r"p(ins?\b|hotoshoots?|l(aylist|ush(ies?)?))|"
    r"re(ferenc(es?|ia)|watch)|"
    r"s(c(hool ?idol|reen ?shots?\b)|e(ction|ries|iyuus?)|hips?\b|ip([^a-z]|\b)|ky|"
    r"(ifs)?orter|o(los?\b|ng\b|undtrack)|p(inoff|otted)|ta(ff|rt[ :]dash|ys\b)|"
    r"u(b ?units?|nshine|per ?star))|"
    r"t(cg|h(emed?|ing)\b|ier ?list\b|wt\b)|"
    r"u['’]s|"
    r"v(as?|ids?|n)\b|"
    r"wa(ifus?|tch party)\b|"
    r"yuri\b)|"
    r"love[^\S\r\n]?live( ?!? +(vs|X)| fest?|-esque)\b|"
    r"lovelive(-(a(nime|s\.bushimo\.jp)|fanfunfestival|news\.bsky\.social)|_staff|"
    r"['’]?d\b)|#lovelive(art|_)|\bLL( ?fest? ?2?\b|heardle|s(ip|taff))|"
    # Love Live, (and) [other idol franchise]
    r"\blove live, (and )?(aikatsu|ban(dori|g dream)|d4dj|i(dolm[a@]ster|m[a@]s)|"
    r"pr(ipara|oject sekai)|u(ma ?musume|ta( no prince|pri)))|"
    # related word + Love Live
    r"\b((dan|enjoy|hate|is thi|love|m(eet|is)|previou|serie|th([ai]nk|ings)|"
    r"variou|(?<!it )wa)s|(cosplay|draw)(ing|s)?|c(d|over)s? of|thank you|peak|"
    r"li(ke[ds]?|nk li[kv]e)|(ban(dori|g dream)|gundam|i(dol ?m[a@s]ter|m[a@]s))"
    r"\W?( and)?|love you) love ?live\b|\b(pre|non)-love ?live\b|\bsim_lovelive|"
    r"リンクライクラブライブ|ラブライ(ブ[!！\s]*(サンシャイン|スーパースター)|バー)|"
    # School idol
    r"スクールアイドル|\bschool ?idol ?((festiv|music)al|project)|"
    # Games
    r"\bl(l|ove ?live ?)sif2?\b|\b(ll)?sif(as\b|\s?all[\s\-]?stars)|"
    r"\bLL(_|official-)cardgame|#ラブカ\b|ラブカ感謝祭|"
    # ぷちぐる but not ぷちぐるみ
    r"ぷちぐる([^み]|$)|puchiguru\b|"
    # Love Live! School Idol Project
    # NOTE: Printemps, lily white, BiBi not included due to too many false positives
    r"音ノ木坂?|otonokizaka|"
    r"([^a-z]|\b)(?-i:[μµ])(['’‘`´′]s(ic)?|sic\s?forever)([^a-z]|\b)|"
    r"高坂\s?穂乃果|絢瀬\s?絵里|南\s?ことり|園田\s?海未|星空\s?凛|西木野\s?真姫|東條\s?希|"
    r"小泉\s?花陽|矢澤\s?にこ|nico\snico\sni+\b|#niconiconi+\b|\bminalinsky\b|ミナリンスキー|"
    r"エリーチカ|\belichika\b|(?<!くる)りんぱな|\b(nico)?rinpana\b|金曜凛ちゃんりんりんりん|火曜日かよちゃん|"
    r"(にこ|ほの)まき(?![ゃゅょ])|のぞえり|ことうみ|(?<!りゅ)うみ(えり|こと)|"
    r"(?<!@)\b((kotoum|nozoel)i|nicomaki(?! tensai))\b|"
    r"([^a-z]|\b)(snow ?halation|mermaid festa)([^a-z]|\b)|bokura wa ima no naka de|"
    # A-RISE
    r"綺羅\s?ツバサ|優木\s?あんじゅ|統堂\s?英玲奈|"
    # Love Live! Sunshine!!
    # NOTE: AZALEA not included due to too many false positives
    r"(^|[^三土])浦の星女?|uranohoshi|([^a-z0-9]|\b)aq(ou|uo)rs([^a-z0-9]|\b)|"
    r"(\W|\b)cyaron!?(\W|\b)|guilty\s?kiss([^a-z]|$)|"
    # AiScReam (Ayumu, Shiki, Ruby)
    r"([^a-z]|\b)ai[♡\-]?scream|愛♡スクリ〜ム|"
    # Yohane the Parhelion
    r"幻(日のヨハネ|ヨハ)|genjitsu ?no ?yohane|yohane ?the ?parhelion|"
    r"sunshine in the mirror|blaze in( the)? deepblue|"
    r"numazu( in( the)?)? mirage|#ヨハネ(生誕|誕生)祭|"
    r"高海\s?千歌|桜内\s?梨子|松浦\s?果南|黒澤\s?(ダイヤ|ルビィ?)|渡辺\s?[曜月]|津島\s?善子|"
    r"国木田\s?花丸|小原\s?鞠莉|"
    r"がんば(ルビ|るび)|(^|[^@])ganbaruby|today['’]s maru\b|maru's month|ヨキソバ|"
    r"よし(ルビ|りこ)|#よしまる|るびまる|"
    r"\b((ruby|yoha)maru|yo((shi|ha)riko|u(chika|riko))|diamari)\b|"
    r"(永久|\beikyuu\s?)(hours|stage)|"
    # Saint Snow
    r"(?<!\bRT @)(?<!x.com/)saint\s?snow([^a-z]|$)|鹿角\s?(理亞|聖良)|"
    # Nijigasaki
    r"虹ヶ咲(?!学園交通運輸研究部)|ニジガク|(アニ|エイ)ガサキ|(あに|えい)がさき|にじ(よん|ちず)|"
    r"([^a-z]|\b)((nij|an|e)igasaki|niji(chizu|gaku|yon))([^a-z]|\b)|a・zu・na|qu4rtz|"
    r"([^a-z\u00C0-\u024F\u1E00-\u1EFF]|\b)(diver"
    r" ?diva|r3birth)([^a-z\u00C0-\u024F\u1E00-\u1EFF]|\b)|虹[4-9]th|"
    r"tokimeki (express|r(unners|oadmap to the future))|^me, a taylor\b|#TOKIMEKIの春|"
    r"(ゆう|せつ|しお|#残業)ぽむ|ぽむせつ|\b(sets|yu?)upomu\b|\bsetsuayu\b|"
    r"高咲\s?侑|上原\s?歩夢|中須\s?かすみ|桜坂\s?しずく|朝香\s?果林|宮下\s?愛|近江\s?(彼方|遥)|"
    r"優木\s?せつ菜|中川\s?菜々|エマ・?ヴェルデ|天王寺\s?璃奈|三船\s?栞子|ミア・?テイラー|鐘\s?嵐珠|"
    r"(?<!ちら)かすみん|#ひなきちゃんの誕生日まであと\b|"
    # Love Live! Superstar!!
    r"([^a-z]|\b)(or|tuto|w+)liella([^a-z]|\b)|ちゅーとりえら|リエラジ|"
    r"結ヶ丘|yuigaoka|5yncri5e!?|kaleidoscore|トマカノーテ|tomakanote|スパスタ[3３]期|"
    r"澁谷\s?かのん|唐\s?可可|嵐千\s?砂都|平安名\s?すみれ|葉月\s?恋|桜小路\s?きな子|米女\s?メイ|"
    r"若菜\s?四季|鬼塚\s?(夏美|冬毬)|ウィーン・?マルガレーテ|"
    r"(?<![\u30a1-\u30faー])ク[ウゥ]ク[ウゥ]ちゃ|oninatsu|オニナッツ|sumikeke|"
    r"聖澤悠奈|柊\s?摩央|"
    # Link! Like! Love Live! / Hasunosora
    r"hasu\s?no\s?sora|\blink(ura|-like-lovelive)\b|蓮ノ(空|休日)|"
    r"^(?!(.|\n)*\broses?\b(.|\n)*$)((.|\n)*\bcerise\s?bouquet\b(.|\n)*)|"
    r"スリーズブーケ|dollches(tra(?!-art)|\b)|ドルケストラ|mira-cra\spark!?|"
    r"みらくらぱーく[!！]?|\bkahomegu\b|かほめぐ(♡じぇらーと)?|([^a-z]|\b)edel(\s?note|inien)|"
    r"るりのとゆかいなつづりたち|ruri[&＆]to|かほるり|ハロめぐ|#新メンバーお披露目105期|"
    r"(\b|[^a-z])(with[x×]station|fes[x×]live|bloom[^\S\r\n]+garden[^\S\r\n]+party)|"
    r"PRINCEε[＞>]ε[＞>]|Nεw\sBlack|ichigo\smilk\slove|咲かnow|"
    r"berry[^\S\r\n]merry go round|"
    r"10\d期.*(\b|[^a-z])bgp(\b|[^a-z])|(\b|[^a-z])bgp(\b|[^a-z]).*10\d期|"
    r"乙宗\s?梢|夕霧\s?綴理|藤島\s?慈|日野下\s?花帆|村野\s?さやか|大沢\s?瑠璃乃|百生\s?吟子|"
    r"徒町\s?小鈴|安養寺\s?姫芽|大賀美沙知|桂城\s?泉|セラス[・\s]?柳田[・\s]?リリエンフェルト|"
    r"錦上[^\S\r\n]?マイカ|令沢[^\S\r\n]?葵|紫輪[^\S\r\n]?みおん|"
    # Love Live! Bluebird
    # NOTE: "L(ove) High School" not included due to too many false positives
    r"いきづら[い絵]部|イキヅ(ライブ|LIVE配信)|\bikizu( ?(live|raibu))?\b|love学院|"
    r"知らんらんらじお|(^|[^a-z'’])chaki[!！]|mi[x×]nori\s?[=＝]\s?tea|"
    r"(\b|[^a-z])(plumina|sh1on)(\b|[^a-z])|"
    r"高橋\s?ポルカ|麻布\s?麻衣|五桐\s?玲|駒形\s?花火|金澤\s?奇跡|調布\s?のりこ|春宮\s?ゆくり|"
    r"此花\s?輝夜|山田\s?真緑|佐々木\s?翔音|チュン先生|\bchun[ -]sensei|"
    r"\b(polka_lion|My_Mai_Eld|G_Akky304250|hanabistarmine|MiracleGoldSP|Noricco_U|"
    r"Yukuri_talk|Rollie_twinkle|LittlegreenCom|ShaunTheBunny)"
    r"((?!(\.[a-z0-9]{2})+\b)[^a-z]|$)|regain again llllove|"
    r"dou[- ]da[?？]? doing[!！]?|(\b|[^a-z])tale of primavera(\b|[^a-z])|"
    # Concerts
    r"異次元フェス|ijigen\sfest?|#(llsat_|虹ブンブンビー_day[12])|"
    r"([^\u30a1-\u30fa]|\b)(ラ[!！]?フェス(?!タ)|フェス[2２]([^0-9０-９]|\b))|"
    # Community stuff
    r"\bteam onibe\b|\bonib(e|ased)([^a-z’]|$)|(schoolido\.lu|idol\.st)(?!/user/)|"
    r"#(HasuTH_Tran|L(L_Calendar_Collab_|TYohane)|todayinlovelivehistory|"
    r"yuinoreadshasu)|([^a-z]|\b)OurSIF([^a-z]|$)|\bidoltober|\bnijikart|puchiball|"
    r"\bloveliveradio\.ca|lovelive(-kaga|matocha)\.com|mypick\.rurino\.dev",
    re.IGNORECASE,
)
SCHOOL_IDOL_RE = re.compile(r"\bschool ?idol", re.IGNORECASE)
SOLDIER_GAME_RE = re.compile(r"([^a-z]|\b)soldier game([^a-z]|\b)", re.IGNORECASE)
YOHANE_RE = re.compile(r"\b(?<!@)yohane(?!(-label|.*mbatiza[jt]i))\b", re.IGNORECASE)
CATCHU_RE = re.compile(
    r"([^A-Za-z$\-]|^)(C[Aa]t[Cc][Hh]u|catchu|CATCHU)!?([^A-Za-z\-]|\b)"
)
SUNNYPA_RE = re.compile(r"(\b|[^a-z])sunny( ?pas(sion)?|pa)(\b|[^a-z])", re.IGNORECASE)
GKSS_RE = re.compile(
    r"([^a-z=]|^)(?-i:GKSS|gkss)([^a-z]|\b)|"
    r"([^a-z]|\b)(burn[:： ]born|wake[:：]woke)([^a-z]|\b)",
    re.IGNORECASE,
)
VANILLAKUNIKIDA_RE = re.compile(r"\bDay \d+|maru|sunshine|zura", re.IGNORECASE)
CHARACTER_NAMES = set(
    {
        # μ's
        ("Honoka", "Kou?saka", False),  # First name, Last name, First-Last order only
        ("Eli", "Ayase", False),
        ("Kotori", "Minami", False),
        ("Umi", "Sonoda", False),
        ("Rin", "Hoshizora", False),
        ("Maki", "Nishikino", False),
        ("Nozomi", "Tou?jou?", False),
        ("Hanayo", "Koizumi", False),
        ("Nico", "Yazawa", False),
        # A-RISE
        ("Kira", "Tsubasa", False),
        ("Anju", "Yuu?ki", False),
        ("Erena", "Tou?dou?", False),
        # Aqours
        ("Chika", "Takami", False),
        ("Riko", "Sakurauchi", False),
        ("Kanan", "Matsuu?ra", False),
        ("(Dia|Ruby)", "Kurosawa", False),
        # NOTE: Watanabe You/You Watanabe included in pattern builder to try to skip
        # posts mentioning other people with Watanabe in their names, has the phrase
        # "thank you Watanabe", or contains "Lazarus" anywhere in the post
        ("Tsuki", "Watanabe", False),
        ("Yoshiko", "Tsushima", False),
        ("Hanamaru", "Kunikida", False),
        ("Mari", "(?<!Money )Ohara", False),
        # Saint Snow
        ("Kazuno", "Leah", True),
        # NOTE: Leah Kazuno included in pattern builder to try to skip posts containing
        # both "Donkey/Diddy Kong" and a speedrunner named "LeahKazuno"
        ("Sarah", "Kazuno", False),
        # Nijigasaki
        ("Yuu?", "Takasaki", False),
        ("Ayumu", "Uehara", False),
        ("Kasumi", "Nakasu", False),
        ("Shizuku", "Ou?saka", False),
        ("Karin", "Asaka", False),
        ("Ai", "Miyashita", False),
        ("(Kanat|Haruk)a", "Konoe", False),
        ("Setsuna", "Yuu?ki", False),
        ("Nana", "Nakagawa", False),
        ("Emma", "Verde", True),
        ("Rina", "Tennou?ji", False),
        ("Shioriko", "Mifune", False),
        # NOTE: Mia Taylor included in pattern builder to prevent generating a pattern
        # for "MiaTaylor" due to too many false positives
        ("Lanzhu", "Zhong", False),
        # Liella
        ("Kanon", "Shibuya", False),
        ("Keke", "Tang", False),
        ("Chisato", "Arashi", False),
        ("Sumire", "Heanna", False),
        # NOTE: Ren Hazuki included in pattern builder to try to prevent posts about
        # Ren Hazuki from "The Expanse" from being added
        ("Hazuki", "Ren", True),
        ("Kinako", "Sakurakoji", False),
        ("Mei", "Yoneme", False),
        ("Shiki", "Wakana", False),
        ("(Natsum|Tomar)i", "Onitsuka", False),
        ("Wien", "Margarete", True),
        # Sunny Passion
        ("Yuu?na", "Hijirisawa", False),
        ("Mao", "Hiiragi", False),
        # Hasunosora
        ("Kozue", "Otomune", False),
        ("Tsuzuri", "Yugiri", False),
        ("Megumi", "Fujishima", False),
        ("Kaho", "Hinoshita", False),
        ("Sayaka", "Murano", False),
        ("Rurino", "Osawa", False),
        ("Ginko", "Momose", False),
        ("Kosuzu", "Kachimachi", False),
        ("Hime", "Anyoji", False),
        ("Sachi", "Ogami", False),
        ("Izumi", "Katsuragi", False),
        ("Ceras", "Yanagida", True),
        ("Yanagida", "Lilienfeld", True),
        ("Ceras", "Lilienfeld", True),
        ("Maika", "Kinjou?", True),
        ("Aoi", "Reizawa", True),
        ("Mion", "Shirin", True),
        # LL Bluebird
        ("Polka", "Takahashi", False),
        ("Mai", "Azabu", False),
        ("Akira", "Gotou?", False),
        ("Hanabi", "Komagata", False),
        ("Miracle", "Kanazawa", False),
        ("Noriko", "Chou?fu", False),
        ("Yukuri", "Harumiya", False),
        ("Aurora", "Konohana", False),
        # NOTE: Midori Yamada included in pattern builder to try to skip posts
        # containing "Heather Midori Yamada"
        ("Yamada", "Midori", True),
        ("Shion", "Sasaki", False),
    }
)

EXCLUDE_RE = re.compile(
    # Words that end with "love" + live(r)
    r"[a-z0-9_]-?love ?live(rs?)?|"
    # "love" + words that start with "live(r)"
    r"love ?live(r(?!s)|(?!(rs?|e{2,19}\b)))[a-z0-9\-]|"
    # =LOVE live (unrelated J-pop girl group)
    r"[=＝]love live|"
    # The great "I love live [something]" hoarde
    # - I('d/'ll/'ve)/he/she/they (both)/you (all)/y'all/you'll/we (all/both)/gotta/
    #   got to/have to/learn(ed) to/like to/who/could/anyone (else), people/ppl (in
    #   [some place]), my ... and sister/brother/wife/etc.
    r"\b((i|s?he|they)(['’]?(d|ve|ll))?|y(ou(['’]ll)?|(ou |['’])all)|gotta|who|could|"
    r"(we|they)( (all|both))?|(got|have|l(earn(ed)?|ike)) to|my .+and [a-z]+[a-z]|"
    r"(p(eople|pl)s?|[a-z]{3,}(?<!(?<![cix])e)(?<!a)s)( in (the )?[a-z]+[a-z])?|"
    r"those( that)?|anyone( else['’]s|( else)?( (o(ver|ut) )?t?here)?)?)"
    # - *ly/also/always/bloody/can('t)/cannot/(sure) do/does/don't (but not "don't
    #   do")/even/either/f*king/hecking/just/kinda/kind of/lowkey/never/not/still/
    #   (came/come/grew/have/happen(ed/s)/use(d)/tend (not)) to/too/will/would('ve)/
    #   ... and
    r"(( ?,)? ([a-z]+ly|al(so|ways)|bloody|can((['’]|((['’]?t)? )?no)t)?|(sure )?do|"
    r"d(id|o(es(n['’]?t)|n['’]?t(?! do\b)))|e(ven|ither)|(f[a-z]*|hec)ki?n[g'’]?|just|"
    r"kind(a| of)|lowkey|n(ever|ot)|(st|w)ill|would(['’]ve)?|[a-z]+[a-z] (and|&)|"
    r"((c[ao]me|ha(ve|ppen(ed|s)?)|used?|grew) t|s|t(o|end( not)? t))o))*"
    # - love live [something]/love liver(s)/love Live (as in a band named LĪVE, Ableton
    #   Live music software, or typo of "love life") but not "love live and/as well/but/
    #   so/sm"
    r' ((lo+ve )+live((?! (a(nd|s well)|but|s[mo])\b),? &? ?[#{\[("“]?\w+\b|rs?)|'
    r"love live($|[^\s\w]| \w+))|"
    # "love live music/comedy/theater" at start of sentence or after any emoji but not
    # "love live music/comedy/theater is/was"
    r"(^|[^\w ] *)love live (music|comedy|theat(er|re))\b(?! ((i|wa)s\b))|"
    # "love live [something]" after *ly/f*king/hecking/bloody but not "early/only/silly"
    r"(([a-z]+(?<!\bear)(?<!\bon)(?<!\bsil)ly|(f[a-z]+|hec)ki?n[g'’]?|bloody) +)"
    r"love live \w+\b|"
    # "also/and/but (still) love live [something] (for)" at end of sentence but not
    # "also/and/but love live does(n't)/got/had/has/is/was/will"
    r"(a(lso|nd)|but) (still )?love live(?! (does(n['’]?t)?|got|ha[ds]|(i|wa)s|will)\b)"
    r"( [a-z]+[a-z]){1,2}( for\b| ?[^\w ]|$)|"
    # It's/What a ... to love live [something]
    r"(it['’]?s|what) a ([\w'’\-]+ +)+to love live [a-z]+[a-z]|"
    # "love live music" at end of sentence but not "about/i(t)s/of/perform/to love live
    # music"
    r"(?<!\babout )(?<!\bit['’]s )(?<!\bits )(?<!\bis )(?<!\bof )(?<!\bperform )"
    r"(?<!\bto )love live music *[^\w ]|"
    # "used to love live music" (all other cases not caught by the Great "I love live
    # [something]" Hoarde pattern)
    r"\bused to love live music\b|"
    # Words/phrases starting with "love live"
    r"\blove live ("
    # - love live @ (usually songs ending with "Love" + "live @ [some place/event]")
    # - love Live 2D (as in Live2D animation technique/software)
    r"@ |2d|"
    # - love live acoustic/action
    # - love Live Aid (1985 charity concert, usually YT video titles with "[song name
    #   ending with "Love"] Live Aid 1985")
    # - love Live A Live (video game title)
    # - Love Live Alive (Genesis Climber MOSPEADA OVA)
    # - love live ammo (usually "Republicans love live ammo and dead kids")
    # - love live and be happy/nice/etc.
    # - love "Live and Dangerous" (album by Thin Lizzy)
    # - love "LIVE and FALL" (album by Xdinary Heroes)
    # - love live and let/play
    # - "Love Live A$AP" (typo of "LONG.LIVE.A$AP" or "LIVE.LOVE.A$AP" by A$AP Rocky)
    # - love live at (usually songs ending with "Love" + "live at [some place/event]"
    #   but not "love live at all/it(')s/the time")
    r"a(c(oustic|tion)|id| ?live|mmo|nd (be|dangerous|fall|let|play)\b|[s$]ap|"
    r"t\b(?! (all|it['’]?s|the time)\b))|"
    # - love "Live and Learn" (usually Sonic Adventure 2 theme song)
    r"(and|&) learn\b|"
    # - love live band/bait(s)/betting/beyond/bootlegs/broadcasting
    # - Love Live Boat
    # - Love Live Bleeding (typo of "Love Lies Bleeding")
    r"b(a(nd\b|its?)|eyond|(ett|leed|roadcast)ing|o(at|otlegs))|"
    # - Love live Canada (typo of "Long live Canada")
    # - love live cams/captioning/cricket
    r"c(a(ms|nada|ptioning)|ricket)|"
    # - love live (and/or) die
    # - love "Live and Let Die" (James Bond movie title)
    # - love "Live Die Repeat" (alt name of "Edge of Tomorrow" movie)
    r"((and|&|or) (let )?)?die( repeat)?\b|"
    # - love live demos/direction/dragons
    r"d((emo|ragon)s|irection)|"
    # - love live entertainment
    r"entertainment|"
    # - love live fact checking
    # - Love Live Festival (usually rock music festival by @solidents.bsky.social)
    # - love live folk
    # - love "Live Free and Die Hard"
    # - love live from (usually songs ending with "Love" + "live from [some place]",
    #   also includes "love Live from Daryl's/Tubby's House")
    r"f(act checking|estival|olk\b|r(ee (and|&) die hard|om))|"
    # - love live happy/happily (ever after)
    # - love live him
    # - love live hockey
    r"h(app(il)?y|im\b|ockey)|"
    # - love live in (t)here/him/me/them/you
    # - love "Live in Colo(u)r" (sometimes typo of "love Life In Color")
    # - love live interaction
    r"in( (colou?r|(hi|the)m|me|t?here|you)\b|teraction)|"
    # - Love Live Italian
    # - love live within
    r"(italia|withi)n|"
    # - love live jazz
    r"jazz|"
    # - love live (and) laugh
    r"(and )?laugh|"
    # - love live letter/life/long/loud (music)
    # - Love Live Local (small business related nonprofit in Cape Cod, MA)
    # - "love live love" but not "love live love wing bell"
    r"l(etter|ife|o(cal\b|ng|ud( music)?|ve(?! wing bell)))|"
    # - love live moments/music at/and
    r"m(oments|usic a(nd|t)\b)|"
    # - love live now at/on
    r"now (at|on)\b|"
    # - love live oak(s)/on [MTV/stage]
    r"o(aks?|n (MTV|stage))|"
    # - love live premiere(s)
    # - love live private (typo of "love life private")
    r"pr(emieres?|ivate)\b|"
    # - love live radio/reacting/reaction(s)/recording(s)/renditions
    # - love live rock (typo of "long live rock")
    # - love "Live Rust" (album by Neil Young & Crazy Horse)
    r"r(adio|e(acti(ng|ons?)|cordings?|nditions)|ock|ust)|"
    # - love live service/sport(s)/streaming/stream(s)/strings
    # - love Live Score (some sports app)
    # - Love Live Serve(r) (some random YTuber)
    # - Love Live Sweets (unrelated local bakery in New Jersey)
    r"s(core|erv(er?|ice)|ports?|tr(eam(ing|s)?|ings)|weets)|"
    # - love live tables/tapes/television/texting/theater/their/trees/tweeting
    # - "love live TV" but not "Love Live TV anime"
    # - love "Live to Live" (song from Hazbin Hotel S2)
    # - love "Live to Tell" (song by Madonna)
    # - love "Live Through This" (usually album by Hole)
    r"t((a(bl|p)|re)es|elevision|(ex|wee)ting|h(e(at(er|re)|ir)|rough this)|"
    r"v(?! anime)|o (live|tell))|"
    # - "love live the" (usually typo of "long live the") but not "Love Live the
    #   competition/most/movie/Musical/other/same/School Idol"
    r"the\b(?! (competition|m(o(st|vie)|usical)|other|s(ame|chool idol))\b)|"
    # - love live tour/your
    r"[ty]our|"
    # - "love live ur" (usually typo of "long live ur") but not "Love Live UR ... card"
    r"ur (?!.*\bcards?\b)|"
    # - love Live Wire
    # - "love live with you" (usually typo of "love living with you")
    r"wi(re|th you)|"
    # - love live (pro) wrestling
    r"(pro[- ])wrestling|"
    # - love live bands/gigs/mealworms/performances/photos/shows/versions
    # - "Love Live in Paris" (typo of "Lover (Live from Paris)" album by Taylor Swift)
    r"(band|gig|mealworm|p(erformance|hoto)|show|version|in pari)s|"
    # - 196x/197x/198x/199x after "love live" (usually live concert recordings)
    r".*\b19[6-9][0-9]\b)|"
    # [Artist] - [song name ending with "love"] live
    r"\w+ [\-\u2013] .+ love live\b[^!]|"
    # love/LOVE Live, LOVE live
    r"(?-i:(love Live|LOVE [Ll]ive))|"
    # can love live enough (sometimes typo of "can love life enough")
    r"\bcan love live enough|"
    # just/my/[plural word] ... love liver (body part or food)
    r"\b(just( [a-z]+[a-z])?|my( ([a-z,'’]{3,}|&))+|[a-z]{3,}s( [a-z]{3,}){,2})"
    r" love liver\b|"
    # Words/phrases ending with "love live"
    r"\b("
    # - "2Kindsa Love" live (song by The Jon Spencer Blues Explosion)
    r"2 ?kindsa|"
    # - about/confess(ed/es/ing) his/her/their love live (usually typo of "about his/
    #   her/their love life/lives")
    r"(about|confess[a-z]*) (h(er|is)|their)|"
    # - "Abandoned Love" live (song by Bob Dylan)
    # - "ABC Dream CUP 2015 LOVE LIVE" (live concert by Acid Black Cherry)
    # - absolutely love live [something]
    # - "Ain't Talkin' 'bout Love" live (song by Velvet Revolver or Van Halen)
    # - "A Little Love" live
    r"a(b(andoned|c dream cup 2015|solutely)|in['’]?t talkin['’]? ['‘’]?bout| little)|"
    # - stuff ending with "my love live":
    #   - "All My Love" live (usually song by Coldplay or any song name ending with
    #   that phrase)
    #   - "Best of My Love" live (usually song by either Eagles or The Emotions)
    #   - "Darker My Love" live (song by T.S.O.L.)
    #   - "Darkness at the Heart of My Love" live (song by Ghost)
    #   - "Farewell My Love" live (song by The Temptations)
    #   - "I Feed You My Love" live (song by Margaret Berger)
    #   - "If You Were My Love" live (song by Stevie Nicks)
    #   - "Kissing My Love" live (song by Bill Withers)
    #   - "Make You Feel My Love" live (song by Bob Dylan or Adele)
    #   - "To Bring You My Love" live (song by PJ Harvey)
    r"(all|best of|dark(er|ness at the heart of)|farewell|if you were|kissing|"
    r"make you feel|(I feed|to bring) you) my|"
    # - stuff ending with "is love live":
    #   - "All You Need Is Love" live (usually song by The Beatles)
    #   - "The Blood Is Love" live (song by Queens Of The Stone Age)
    #   - "What The World Needs Now Is Love" live (usually covers of 1960s song by
    #     Jackie DeShannon)
    #   - "What Time Is Love" live (usually song by The KLF)
    #   - his/her (... and) love live (usually typo of "his/her ... love life")
    #   - "Prophecy x This Love" live (song by Taylor Swift)
    r"((all you need|what t(he world needs now|ime)|the blood) |prophecy x th)is|"
    r"his( ([a-z]+,? )+and)?|her ([a-z]+,? )+and|"
    # Art(ist(s))/band(s)/music/people/[some plural word] I/you/etc. (... and) love live
    r"(art(ist)?|band|music|people|[a-z]+s) (i|you|they)( ([a-z]+[a-z],? )+(and|&))?|"
    # - "Bad Love" live (usually song by Key or Eric Clapton) but not "how bad Love Live"
    r"(?<!how )bad|"
    # - "Baby Love" live (usually song by either The Supremes or Mother's Finest)
    # - "Barbed Wire Love" live (song by Stiff Little Fingers)
    # - "Black Love" live
    # - "Blind Love" live (different songs by different artists)
    # - "Bold as Love" live (song by John Mayer)
    # - "Bye Bye Love" live (usually song by The Everly Brothers or Simon & Garfunkel)
    r"b(aby|arbed wire|l(ack|ind)|old as|ye bye)|"
    # - stuff ending with "it's love live":
    #   - "Because It's Love" live (song by The Kelly Family)
    #   - "When It's Love" live (song by Van Halen)
    r"(because|when) it['’]s|"
    # - can/could you not love live
    # - "Can't Buy Me Love" live (usually song by the Beatles)
    # - "Can't Get Enough of Your Love" live (song by Bad Company)
    # - "Can't Hide Love" live (usually song by D'Angelo)
    # - complicated love live (typo of "complicated love life")
    # - "Computer Love" live (song by Kraftwerk)
    # - "Connected by Love" live (song by Jack White)
    # - "Cosmic Love" live (usually song by Florence + The Machine)
    # - Courtney Love live (American pop singer)
    r"c(an['’]?t (buy me|get enough of your|hide)|(an|ould) you not|"
    r"o(mp(licated|uter)|nnected by|smic|urtney))|"
    # - stuff ending with "of love live":
    #   - "Act of Love" live (song by Neil Young and Pearl Jam)
    #   - "All is Full of Love" live (song by Bjork)
    #   - "Any Kind of Love" live (song by REO Speedwagon)
    #   - "A Strange Kind of Love" live (song by Peter Murphy)
    #   - "(The) Book of Love" live (usually song by The Magnetic Fields or its covers)
    #   - "Broken of Love" live (romantic TV series from Thailand)
    #   - "Caravan of Love" live (usually song by The Housemartins)
    #   - "(The) Crush of Love" live (song by Joe Satriani)
    #   - "Dance Me to the End of Love" live (song by Leonard Cohen)
    #   - "Death of Love" live (usually song by James Blake)
    #   - "Definition of Love" live (song by Naomi Sharon)
    #   - "Fire of Love" live (usually album by The Gun Club)
    #   - "Genius of Love" live (song by Tom Tom Club)
    #   - "Glory of Love" live (usually covers of song by Benny Goodman)
    #   - "Hazards of Love" live (album by The Decemberists)
    #   - "In The Name Of Love" live (usually "Stop! In The Name Of Love" or "Pride (In
    #     The Name Of Love)")
    #   - "(The) House of Love" live (usually British alt rock band or song by Christine)
    #   - "Labo(u)r of Love" live
    #   - "Lexicon of Love" live (album by ABC)
    #   - "Light of Love" live (usually song by Florence and the Machine)
    #   - "Miracle of Love" live (song by Eurythmics)
    #   - "Mystery of Love" live (usually song by Sufjan Stevens)
    #   - "Path of Love" live (usually song name)
    #   - "Prisoner of Love" live (song by James Brown)
    #   - "Rhythm of Love" live (song by Scorpions)
    #   - "Rock of Love" live
    #   - "Satellite of Love" live (usually song by Lou Reed)
    #   - "Sacred Kind of Love" live (song by Phyllis Hyman)
    #   - "Shot of Love" live (song by Bob Dylan)
    #   - "Songs of Love Live" (album by Mark Eitzel)
    #   - "Sunday Kind of Love" live (song by different artists, usually Etta James)
    #   - that/what kind of love live (sometimes typo of "that/what kind of love life")
    #   - "The Meaning of Love" live (song by Depreche Mode)
    #   - "The Look of Love" live (song by different artists)
    #   - "(Thee) Most Exalted Potentate of Love" live (song by The Cramps)
    #   - this/that/what kind of love live
    #   - "Tunnel of Love" live (usually song by Dire Straits or Bruce Springsteen)
    #   - "Victim of Love" live (song by Eagles)
    #   - "Vision of Love" live (song by Mariah Carey)
    #   - "Wheels of Love" live (usually "18 Wheels of Love" by Drive By Truckers)
    r"(a(ct|ll is full)|b(ook|roken)|c(aravan|rush)|fire|g(enius|lory)|h(azards|ouse)|"
    r"d(ance me to the end|e(ath|finition))|in the name|l(abou?r|exicon|ight)|"
    r"p(ath|risoner)|m(iracle|ost exalted potentate|ystery)|(any|s(acred|unday|trange)|"
    r"[tw]hat|this) kind|r(hythm|ock)|s(atellite|hot|ongs)|t(he (look|meaning)|unnel)|"
    r"vi(ctim|sion)|wheels) of|"
    # - stuff ending with "in love live":
    #   - "Accidentally in Love" live (song by Counting Crows)
    #   - be in love live
    #   - "Crazy in Love" live (song by Beyonce)
    #   - couple (*ly) in love live
    #   - "Dangerously in Love" live (album by Beyonce)
    #   - "Do You Believe In Love" live (song by Huey Lewis and the News)
    #   - "Drunk in Love" live (song by Beyonce)
    #   - "Fall(s) in Love" live (usually different songs by different artists or any
    #     song name ending with that phrase)
    #   - "Fallin(g) in Love" live (usually different song names ending with that phrase)
    #   - fell in love live
    #   - "I'm In Love" live (usually "Friday I'm In Love" by The Cure or cover by
    #     Robert Smith and Olivia Rodrigo or song names ending with that phrase)
    #   - "I'm Not in Love" live (usually song by 10cc)
    #   - "I'm Always in Love" live (song by Wilco)
    #   - "Lost In Love" live (usually song/album by Air Supply)
    #   - "Paris in Love" live (album by Ibrahim Maalouf)
    #   - so in love live
    #   - "Stone in Love" live (song by Journey)
    r"(accidentally|be|c(ouple( [a-z]+ly)|razy)|d(angerously|o you believe|runk)|"
    r"f(all(in[g'’]?|s)?|ell)|lost|paris|s(o|tone)|i['’]?m( (always|not))?|"
    r"you( a|['’])re) in|"
    # - "Destination: Love Live" (album by The Make-Up)
    # - "Divine Love" live
    # - does not/doesn't love live [something]
    r"d(estination:?|ivine|o(es)?( not|n['’]t))|"
    # - "Dream Love" live (song by Yoko Ono) but not "my/BanG Dream Love Live"
    r"(?<!BanG )(?<!my )dream|"
    # - eat love live
    # - "Eternal Love" live
    # - "Everlasting Love" live (usually song by Robert Knight or its covers)
    # - "Expresso Love" live (song by Dire Straits)
    r"e(at|ternal|verlasting|xpresso)|"
    # - "Faithless Love" live (song by Linda Ronstadt)
    # - "Fake Love" live (song by BTS)
    # - "Feelin' Love" live (song by Paula Cole)
    # - "Feel Like Makin' Love" live (song by Roberta Flack or Bad Company)
    # - feel the love live
    # - fight love live (usually Filoli, California historical marker)
    # - find love live
    # - "Flawless Love" live (album by Jaejoong)
    # - "Frozen Love" live (song by Buckingham Nicks)
    # - "From [some place] With Love" live
    r"f(a(ithless|ke)|eel(in['’]?| (like makin['’g]?|the))|i(ght|nd)|lawless|"
    r"ro(m( the)? (\w+ ){1,3}with|zen))|"
    # - stuff ending with "for love live":
    #   - "A Time for Love" live (usually song by Tony Bennett or its covers)
    #   - "Ain't No Cure for Love" live (song by Leonard Cohen)
    #   - "Exist for Love" live (song by Aurora)
    #   - "Fool for Love" live (different songs by different artists)
    #   - "Kill for Love" live (usually song by Lady Gaga)
    #   - "Living for Love" live (song by Madonna)
    #   - "Out for Love" live (song from "Hazbin Hotel" animated series, but not "came
    #     out for love live")
    #   - "(Bardic) Quest for Love" live (indie visual novel game)
    #   - "Ready for Love" live (usually song by Bad Company, but not "get(ting) ready
    #     for love live")
    #   - "Too Late For Love" live (usually song by Def Leppard)
    r"(a(in['’]?t no cure| time)|exist|(foo|kil)l|living|(?<!\bcame )out|quest|"
    r"too late|(?<!\bget )(?<!\bgetting )ready) for|"
    # - G. Love live (American singer/rapper)
    # - Gerry Love live (British rock singer/bass guitar player)
    r"g(er(ard|ry)|\.?)|"
    # - give/send/show (them/me/etc.) some love live
    r"(give|s(end|how)) ([\w'’]+ )*some|"
    # - Helen Love live (Welsh rock band)
    # - "Higher Love" live (song by Steve Winwood)
    # - "Sugar! Honey! Love" live (song by Kali Uchis)
    r"h(elen|igher|oney!?)|"
    # - stuff ending with "your love live":
    #   - "All Your Love" live (usually song by Otis Rush or any song name ending with
    #     that phrase)
    #   - "Bring Your Love" live (song by Madonna)
    #   - "Come And Get Your Love" live (song by Redbone)
    #   - "[song name ending with "For Your Love"]" live
    #   - "Inside Your Love" live
    #   - "[song name ending with "Is Your Love"] live (usually "How Deep Is Your Love"
    #     by Bee Gees)
    #   - in your love live (sometimes typo of "in your love life")
    #   - "Sunshine of Your Love" live (usually song by Cream)
    r"(all|bring|come (and|&) get|for|is|in(side)?|sunshine of) your|"
    # - compassion/happiness/hope/joy/kindness/memory/pain/peace/unity and
    #   ([God/someone]'s/the) love live
    r"(compassion|h(appiness|ope)|joy|kindness|memory|p(ain|eace)|unity),?"
    r" (and|&)( [a-z]+['’]s| the)?|"
    # - Devil Love live (some indie rock artist)
    r"devil|"
    # - stuff ending with "to love live":
    #   - "Goodbye to Love" live (song by The Carpenters)
    #   - "How To Love" live (usually song by Lil Wayne or any song name ending with
    #     that phrase)
    #   - learn/want(ed/ing) to love live [something]
    #   - "Love to Love" live (usually song by UFO)
    #   - "Made to Love" live (song by Xiao Zhan)
    #   - need to love live (sometimes typo of "need to love life")
    #   - reason(s) to love live [something]
    #   - "Slave to Love" live (song by Bryan Ferry)
    #   - "Somebody to Love" live (usually song by Queen or Jefferson Airplane or any
    #     song name ending with that phrase)
    #   - taught/teach(ing) me to love live (sometimes typo of "taught/teach(ing) me
    #     to love life")
    #   - what's/what is not to love live
    r"(goodbye|how|(learn|want)(ed|ing)?|love|made|need|reasons?|s(lave|omebody)|"
    r"t(aught|each(ing)?) me|what(['’]| i)?s not) to|"
    # - (that) I('d) love live [something] (all other cases not caught by the Great "I
    #   love live [something]" Hoarde pattern)
    r"(that)?\bI(['’]d)?|"
    # - "I Feel Love" live (usually song by Donna Summer)
    # - "I'm Outta Love" live (song by Anastacia)
    # - "It Must Be Love" live (song by Madness)
    # - "It's Only Love" live (usually covers of song by The Beatles)
    r"I( feel|['’]m outta|t( must be|['’]s only))|"
    # - "Jungle Love" live (song by either Steve Miller Band or Morris Day & The Time)
    r"jungle|"
    # - "La La Love" live (K-pop song by NCT DREAM)
    # - laugh/let (my/that)/live love live
    # - "Let There Be Love" live
    # - "Lookin' For A Love" live (usually song by J. Gelis Band)
    # - "Loud Love" live (song by Soundgarden)
    # - "Love and Only Love" live (song by Neil Young)
    # - "Love, Hate, Love" live (song by Alice In Chains)
    # - "Love Meeting Love" live (song by Level 42)
    # - "Lucid Love" live (song by Holding Absence)
    r"l(a( la|ugh)|o(okin[g'’]? for a|ud|ve( and only|,? hate,?| meeting))|ive|"
    r"et( (my|th(at|ere be)))?|ucid)|"
    # - "life love live" but not "Link Life Love Live"
    r"(?<!link )life|"
    # - "Lotta Love" live (song by either Neil Young or Nicolette Larson) or "Whole
    #   Lotta Love" live (usually song by Led Zeppelin)
    r"(whole )?lotta|"
    # - "Mad Love" live (usually album by Linda Ronstadt)
    # - Maji Love Live (live concerts by ST☆RISH from Uta no Prince-sama)
    # - "Melty Love" live (visual kei song by Shazna)
    # - "Message of Love" live (song by The Pretenders)
    # - "Message to Love" live (song by Jimi Hendrix)
    # - Mike Love live (American reggae artist)
    # - "Music Was My First Love" live (song by John Miles)
    # - "My True Love" live (song by The Promise)
    r"m(a(d|ji)|e(lty|ssage (of|to))|ike|usic was my first|y true)|"
    # - "Network Love" live (K-pop song by Seventeen)
    # - Nikki Love live
    # - "No Loss, No Love" live (song by Spiritbox)
    # - "No Ordinary Love" live (song by Sade)
    # - "Nothing Without Your Love" live (K-pop song by (Seok-)Jin)
    r"n(etwork|ikki|o( (loss,? no|ordinary)|thing without your))|"
    # - "that/who need(s) more love live"
    r"(that|who) needs? more|"
    # - "Pirate Love" live (song by The Heartbreakers)
    # - "Plastic Love" live (song by Mariya Takeuchi)
    # - "Punch-Drunk Love" live (romantic movie title)
    r"p(irate|lastic|unch[ -]drunk)|"
    # - Quest Love live (famous drummer/DJ)
    r"quest|"
    # - "Radar Love" live (song by Golden Earring)
    # - Radical Love Live (some religious podcast with a Bluesky presence)
    # - really love live [something]
    # - Rinku Love Live (NSFW/R18 AI artist sometimes featured on @mikubot.bsky.social)
    # - "Runaway Love" live (song by Linda Clifford)
    r"r(ad(ar|ical)|eally|inku|unaway)|"
    # - "Same Old Love" live (song by Selena Gomez)
    # - "Save The Love" live (1980 song by オフコース)
    # - Savage Love Live (sex advice podcast by Dan Savage)
    # - "Sexy Love" live
    # - "Show Me Love" live (usually song by Robin S.)
    # - Simon Love live (some random British artist with an official Bluesky account)
    # - "Skinny Love" live (song by Bon Iver)
    # - "Some Kinda Love" live (song by The Velvet Underground)
    # - "Soul Love" live (song by David Bowie)
    # - "Spiritual Love" live (usually song by Urban Species)
    # - spread love live
    # - Stone Love live (usually Jamaican DJ group)
    # - "Strange Love" live (usually song by Depreche Mode or album by T.S.O.L.)
    # - "Stubborn Love" live (song by The Lumineers)
    # - "Super Duper Love" live (song by Sugar Billy or Joss Stone)
    # - "Sweet Love" live (usually song by Anita Baker)
    r"s(a(me old|v(age|e the))|exy|imon|how me|kinny|o(me kinda|ul)|p(iritual|read)|"
    r"t(one|range|ubborn)|uper duper|weet)|"
    # - "[Name]'s love live" (usually typo of "[Name]'s love life") but not "it's
    # - love live"
    r"\w+(?<!it)['’]s|"
    # - hear/saw/see(n) [artist name] perform [song name ending with "Love"] live
    r"(hear|s(aw|een?)) .+ perform .+|"
    # - "Tainted Love" live (song by Soft Cell)
    # - Team Love Live (typo of "Team Love Life")
    # - "The One I Love" live (song by R.E.M.)
    # - "Thing Called Love" live (usually "Crazy Little Thing Called Love" live)
    # - they love live [something] (all other cases not caught by the Great "I love
    #   live [something]" Hoarde pattern)
    # - "Tough Love" live
    # - "(The) Truth About Love" live (song by P!NK)
    r"t(ainted|eam|h(e( one i|y)|ing called)|ough|ruth about)|"
    # - "[plural word] that/who love live" (but not "seems that Love Live")
    r"[a-z]+(?<!seem)s (that|who)|"
    # - "Unconditional Love" live
    r"unconditional|"
    # - would love live [something] (all other cases not caught by the Great "I love
    #   live [something]" Hoarde pattern)
    # - "Wasted Love" live (song by JJ)
    # - we love live [something] (all other cases not caught by the Great "I love live
    #   [something]" Hoarde pattern)
    # - "We Are Love" live (album by The Charlatans)
    # - "We Found Love" live (song by Rihanna feat. Calvin Harris or any song name
    #   ending with that phrase)
    # - "We Got Love" live (usually different songs by The Beach Boys or Jessica Mauboy)
    # - where does love live
    # - whether you('re) ... or (just) love live [something]
    # - with great love live
    # - "Wreckless Love" live (song by either Alicia Keys or Robert Plant)
    r"w(asted|e( (are|found|got))?|he(re does|ther you(['’]re)? .+\b or( just)?)|"
    r"ith great|ould|reckless)|"
    # - 田村ゆかり LOVE♡LIVE (live concerts by seiyuu/J-pop artist Yukari Tamura)
    r"田村ゆかり) love live\b|"
    # [title ending with "Love"] LIVE
    r"(?-i:[Ll]ove LIVE)|"
    # [title ending with "(for/of/to/etc.) Love"] live/LIVE
    r"(?-i:[A-Z]\S+( [a-z]+[a-z])? L(ove l|OVE [Ll])ive)|"
    # - @[user handle ending with ".love"] live
    r"@([a-z0-9\-]+\.)+love live\b|"
    # - [last name]-Love live
    r"[a-z]+-love live|"
    # "Big Love" live (in) (song by Fleetwood Mac or Lindsey Buckingham)
    r"(fleetwood|linds[ae]y|buckingham)(.|\n)+big love live|"
    r"big love live( in|(.|\n)+(fleetwood|linds[ae]y|buckingham))|"
    # "I Need Love" live (different songs by different artists) but not "I need Love
    # Live ([some plural word]) to ..."
    r"\bI need love live\b(?! ([a-z]+s )?(to|2)\b)|"
    # "It Was Love" live (K-pop song by Latency)
    r"latency(.|\n)+\bit was love live|\bit was love live(.|\n)+latency|"
    # "Modern Love" live (song by David Bowie)
    r"bowie(.|\n)+\bmodern love live|\bmodern love live(.|\n)+bowie|"
    # "(The) Power of Love" live (different songs by different artists, except at end
    # of line/post or before exclamation mark)
    r"power of love live(?!!|$)|\b(frankie|huey).+power of love live|"
    # "Trivia:Love" live (song by BTS)
    r"\btrivia( ?承)?[: ]{1,2}love live|"
    # "With Love" live (song by Hilary Duff)
    r"\bduff\b(.|\n)+\bwith love live|\bwith love live(.|\n)+\bduff\b|"
    # "ちょこっとLOVE" live (song by プッチモニ)
    r"ちょこっと[^\S\r\n]?love live\b|"
    # perform(s/ed/ing/ance of)/sing(s/ing)/play(ing/s)/covers [song name ending with
    # "Love"] live on/in(side)/outside/with/again
    r"(perform(ance of|ed|ing|s)?|(play|sing)(ing|s)|covers) .+ (?<!from )love live"
    r"($| +([io]n|(in|out)side|with|again)\b)|"
    # if you (live in/near/around [place name]) ... and/but love live (...) music/comedy
    r"((you(\s+liv|['’]r)e\s+(in|near|around)|if you)\s+.+\s+)?(and|but)\s+love"
    r" live( .+)? (music|comedy)\b|"
    # can/that/will love live on
    r"(can|that|will) love live on|"
    # "her love live" (usually typo of "her love life") but not "her Love Live"
    r"\bher (?-i:(love|LOVE) (live|LIVE))\b|"
    # love liver (and/with/,) bacon/onions/sausage/spinach, love liver disease/pate
    r"love liver(( (and|&|with)|,)? ?"
    r"(bacon|onions|s(ausage|pinach))| (disease|p[aâ]t[eé]))|"
    # "(still) love liver(s and)" at beginning of sentence/after emoji and not before
    # "is/are"
    r"(^|[^\w ] *)(still )?love liver(s and)?(?! (are|is))\b|"
    # "(and) love live [something]" (as a typo of "long live [something]") or "love love
    # love love [something]" but not "(and) love live album/all (at/the)/also/always/
    # and/[plural word] are/as/auf/being/but/can/c'est/could/did/does(n't)/doing/don't/
    # et/foi/gets/going/gone/got/hates/here/I/if/in/is(t)/I'll/I'm/just/kinda/kind of/
    # made/make(s)/making/may [be/have/not]/music [is/was]/needs/never/not/on/or/*ly/
    # please/siempre/should/song(s)/still/tends/there/things/tries/tried/UR ... card(s)/
    # was/what/will/with/would/y"
    r"(([^\w\s:]+? *|^)(and )?(love )+live[\"'”’]?(?! (a(nd|s|uf|l(bum|so|ways|"
    r"l(?! (of|(?!(the|at) )[\w ]+\.))))|\w+ are|b(eing|ut)|c(an|e['’]st)|[csw]ould|"
    r"[dg]oing|d(id|o(es(n['’]?t)?|n['’]?t))|et|foi|g(ets|one)|[gn]ot|hates|just|"
    r"i([f'’]|n(?!(?-i: [A-Z]\w+))|st?)?|kind(a| of)|ne(eds|ver)|o[nr]|t?h(ere|ings?)|"
    r"m(a(de|k(es?|ing)|y( ?be| (have|not)))|usic (i|wa)s)|s(iempre|ongs?|till)|"
    r"[a-z]{2,}ly|please|ur .*?cards?|t(ends|rie[ds])|w(as|hat|i(ll|th))|y)\b)|"
    r"([^\w\s'’,:]+? +|^)(love )+live,)"
    r"( #?[a-z\-'’\u00C0-\u024F\u1E00-\u1EFF]+| [0-9]+)+ ?([^\w ]|$)|"
    # "love love live(r)" at beginning of sentence
    r"([^\w\s]+? *|^)love (love )+liver?\b|"
    # ... and love live(s) here/there
    r" (and|&) love lives? t?here\b|"
    # may/on your/our/his/her/their ... love live
    r"\b(may|on) (h(is|er)|their|y?our) (.+ )?love live |"
    # "(our/my ...) love live" at end of sentence/line/post
    r"\b(my|our) ([a-z][a-z\-']+ ){,2}love live *([^\w ]|$)|"
    # in/may/my love live in, includes:
    # - my ... in love live in (typo of "my ... in law live in")
    # - who live in love live (1 John 4:16)
    r"\b(in|ma?y) love live in\b|"
    # my ... love live to
    r"\bmy (\w+ )?love live to\b|"
    # - my love live is/was (typo of "my love life is/was")
    r"\bmy love live (i|wa)s\b|"
    # her/his/our/their/who(se)/yet/[name]'s ... (and) love live in/on/with
    r"(h(er|is)|(y?ou|thei)r|who(se)?|yet|\w+(?!what)['’]s)( ([a-z]+[a-z]|.+ (and|&)))?"
    r" love lives? ([io]n|with)|"
    # "his/her/their/you(r) (...ing) love live" (sometimes a typo of "love life/lives")
    # or "learn love live" before period/comma/quote mark/"is/was" at end of sentence
    # or post
    r'\b((h(er|is)|their|your?)( [a-z]+ing)?|learn) love live([.,"”]|$| (i|wa)s\b)|'
    # playing [video game title ending with "Love"] live on
    r"\bplay(ing)? .+ love live on|"
    # "love live here/on/there" at end of sentence/post
    r"\blove live (on|t?here) *[^\w ]|"
    # I('d/'m/'ve)/who/my ... saw/heard/[[[got/need/went/etc.] to/gotta/gonna] hear/
    # see]/have heard/seen [song/artist name ending with "Love"] live
    r"\b((I(['’][dm]|ve)?|my( [a-z'’,&]+)+|who) ((([a-z]+ ){,2}to|go(tt|nn)a) "
    r"(h(eard|ear)|s(aw|ee)))|have (heard|seen)) ([\w'’]+ )+love live|"
    # find love live and/your/etc.
    r"\bfind love live \w{3,}\b|"
    # hashtags frequently used in #lovelive/"(#)love live" false positives
    r"#(AEW\w*|b(b2[7-9]|eyondthegates|tg)|couple\w+|eaglerock|F(aith|otoVorschlag)|"
    r"g(od|ratitude)|hope|L(ove(Is(Blind|land\w*)|r|Story|Wins)?|ivemusic)|"
    r"M(o(m|tivation)|usic(Challenge|sky))|(NewYear|ValentinesDay)20[0-9]{2}|"
    r"O(nlyFans|wnOurVenues)|positivity|totp|viral|"
    r"[a-z]+(daymo(rning|tivation)|vibes[a-z]*))\b|"
    # Random artists frequently mentioned in "love live (music)" false positive posts
    r"\b(d(['’]angelo|uran ?duran)|floyd|grateful dead|hot mulligan|john lewis|kahan|"
    r"marley|n(eil young|ick cave)|oasis|phish)\b|"
    # Venue of Love Live (rock music) Festival
    r"\b(blackpool|"
    # The 80's band Art of Noise has a song called "Moments in Love"
    r"art of noise\b|"
    # Macclesfield, UK has a design company called LOVELIVE
    r"macclesfield|"
    # "Speak Now" (Taylor Swift song frequently paired with "Love live" (typo of "Lover
    # live" as in another 1 of her songs/albums))
    r"speak ?now|"
    # Riot Fest (some annual live music festival in Chicago every September)
    r"riot fest\b|"
    # Copacabana (frequently paired with "[song name ending with Love] live")
    r"copacabana\b|"
    # Love Island (romantic reality TV show)
    r"love island\b)|"
    # lovelive.com/net/org/etc.
    r"\blovelive\.[a-z]+[a-z](?:[^.a-z0-9\-]|$)|"
    # "Lush" and "Lovelive" (typo of "Lovelife" album) in the same post
    r"\b(lush\b.+\blovelive|lovelive.+\blush)\b",
    re.IGNORECASE | re.MULTILINE,
)
# ラブライブ false positives:
# - クラブライブ (club live, usually with ファン before it)
# - イコラブライブ (=LOVE live)
# - マジラブライブ (Maji Love Live)
FAKE_RABURAIBU = re.compile(r"(ク|マジ|イコ)ラブライブ")
FAKE_SCHOOL_IDOL_RE = re.compile(
    r"((after|high|middle|old)[ \-]?|(transmigrated into a|your) )school idol|"
    r"(#\w*|@[a-z\-]*)schoolidol[\w\-]*\b|school ?idol ?(story|book)\b",
    re.IGNORECASE,
)
YOU_WATANABE_RE = re.compile(r"\byou ?watanabe", re.IGNORECASE)
FAKE_YOU_WATANABE_RE = re.compile(r"lazarus|thank you watanabe", re.IGNORECASE)
WATANABE_YOU_RE = re.compile(r"\bwatanabe ?you", re.IGNORECASE)
FAKE_WATANABE_YOU_RE = re.compile(
    r"watanabe you(\B|['’][a-z])|\Bwatanabe you|"
    r"watanabe you ([a-z]+[a-z]n['’]?t|are|have|will)\b|lazarus|"
    r"\b((fum|manam|takaak)i|(aki|mom|shinichir)o) watanabe you",
    re.IGNORECASE,
)
FAKE_YOHANE_RE = re.compile(
    r"(artist\b.+|project) yohane|yohane (dean lengol|parakan[aã]|nemu)|"
    r"sha(man ?king|nghai)|touhou|marisa|@[a-z0-9\-]*yohane[a-z0-9\-]*\.[a-z0-9]|"
    r"\byohane yousoro\b",
    re.IGNORECASE,
)
HI_YOHANE_RE = re.compile(r"\bh(e(llo|y)|i+) yohane\b", re.IGNORECASE)
FAKE_MIA_TAYLOR_RE = re.compile(
    r"(@|[a-z0-9_]+)mia ?taylor|\bmia ?taylor[a-z0-9_]+|"
    r"(((^|\n|post |video )by:?|mamma) )mia taylor|cookie girl",
    re.IGNORECASE,
)
FAKE_LIELLA_RE = re.compile(
    "[a-z]+liella|lielland|(?-i:[Ll]iE[lL]{2}[aA])", re.IGNORECASE
)
FAKE_CATCHU_RE = re.compile(
    # Phrases ending with "catchu":
    # - coo coo(l) catchu
    # - don't catchu
    # - go/gonna/gotta/gotchu catchu
    # - (when) I catchu
    # - I'll/I'm catchu
    # - lemme/let me catchu
    # - [something] is so/really/very/etc. catchu (typo of catchy)
    # - need/tried/try(ing)/wait/want to catchu
    # - on catchu (usually typo of "on Catchup")
    # - wanna/will catchu
    r"\b(coo ?cool?|don['’]t|go((nn|tt)a|tchu)?|i(['’](ll|m)|s [a-z]+)?|le(m|t )me|on|"
    r"w(anna|ill)|(need|tr(ied|y(ing)?)|w(a(it|nt))) to) +catchu|"
    # Phrases starting with "catchu":
    # - catchu all/at the/catchme/in/later
    # - (Ricky when I) catchu Ricky
    # - (Don't) catchu slippin (up)
    # - Catchu The Future
    # - Catchu Squishychu (https://klipy.com/gifs/catchu-squishychu)
    # - "catchu up" but not "CatChu up close/next"
    # - catchu p (typo of "catch up")
    # - catchu with (typo of "catchup with")
    r"catchu +((@|at) the|all|catchme|in\b|later|ricky|s(quishychu|lippin)|the future|"
    r"u?p\b(?! (close|next)))|\b(to )?catchu with|\bpinky[ -]catchu\b|"
    # Lartiste (some French artist who has a song titled "Catchu")
    r"\blartiste\b|"
    # youda0403.github.io/catchu (some crane game simulator)
    r"\byouda0403\.github\.io/catchu|"
    # "/catchu..." in truncated URLs
    r"/catchu(\.\.\.|…)",
    re.IGNORECASE,
)
FAKE_SUNNYPA_RE = re.compile(r"\b(haru|urara)\b", re.IGNORECASE)
FAKE_KEKE_TANG_RE = re.compile(r"[a-z]+keke ?tang|keke ?tang[a-z]+", re.IGNORECASE)
FAKE_REN_HAZUKI_RE = re.compile(
    r"(\w+|@)ren ?hazuki|ren ?hazuki[a-z]+|"
    # Posts mentioning a male character from "The Expanse" also named Ren Hazuki are
    # false positives
    r"\bexpanse\b",
    re.IGNORECASE,
)
# Usually "Wien Margareten" (some district in Vienna, Austria)
FAKE_WIEN_MARGARETE_RE = re.compile(
    r"[a-z]+wien ?margarete|wien ?margarete[a-z]+", re.IGNORECASE
)
# Usually katakana words containing "cooker"
FAKE_KUUKAA_RE = re.compile(r"[\u30a1-\u30fa]ー?クーカー|クーカー[\u30a1-\u30fa]")
FAKE_SOLDIER_GAME_RE = re.compile(
    r"\b(alien|(an?|the)( \w+\w){,5}|child|h(is|er)|kid|m((ilitar)?y|iniature)|"
    r"p(lastic|sycho)|s(illy( [a-z]+[a-z])?|tar|pace|uper)|t(heir|oy)|winter)"
    r" soldier game(?! cover)",
    re.IGNORECASE,
)
A_RISE_RE = re.compile(r"a[\-\u2010]rise", re.IGNORECASE)
FAKE_A_RISE_RE = re.compile(
    r"[a-z\u00C0-\u024F\u1E00-\u1EFF\-]a[\-\u2010]rise|"
    r"a[\-\u2010]rise[a-z\u00C0-\u024F\u1E00-\u1EFF\-]|sun a-rise",
    re.IGNORECASE,
)
FAKE_SUKUFEST_RE = re.compile(
    # [some other katakana word/phrase ending in スク] + フェス:
    # - マスクフェス ("mask fest")
    # - アスクフェス ("Ask Fest")
    # - レスクフェス ("risk fest")
    # - ビスクフェス ("Tobisk Fest")
    r"[マアレビ]スクフェス|"
    # Scrum Fest (usually by @yesnobut.com or @warumonogakari.bsky.social)
    r"スクフェス(札幌|大阪|[福盛]岡|神奈川|新潟|仙台|三河|沖縄|金沢|香川|名古屋|ニセコ)|scrum",
    re.IGNORECASE,
)
FAKE_SUKUSTA_SUKUMYU_RE = re.compile(
    # Any katakana word/phrase/name with スクスタ/スクミュ in middle or at end
    r"[\u30a1-\u30f6\u30fc]スク(スタ|ミュ)|"
    # Any katakana word/phrase containing スタンド/スタンプ/スタイル/スタッフ/スタート
    r"スクスタ(ン[ドプ]|イル|ッフ|ート)"
)
FAKE_GKSS_RE = re.compile(
    r"youtu\.be/\w*gkss|forsch|(crash and|(?-i:[A-Z][a-z]+[a-z])) burn|"
    r"gkss (match cup|l(imite|t)d\b)",
    re.IGNORECASE,
)
# Mostly phrases with katakana before リンクラ
FAKE_RINKURA_RE = re.compile(
    r"[\u30a1-\u30fa]ー?リンクラ|リンクラ(イ[^ク]|ベル|ブ(?!レード)|[スッボ])"
)
FAKE_LTTF_RE = re.compile(
    r"[a-z0-9_#]lttf|lttf[a-z0-9_]|youtu(\.be/|be\.com/watch\?v=)\w*lttf\w*|"
    r"lttf tigers",
    re.IGNORECASE,
)
FAKE_AI_SCREAM_RE = re.compile(
    r"(?-i:AI ([Ss]cream|SCREAM)(?!!))|[a-z]+ai scream|ai scream[a-z]+|"
    r"ai Scream Queens|プラットフォーム",
    re.IGNORECASE,
)
BAD_KEYWORDS_RE = re.compile(
    # spam domains
    r"\b(arxiv\b|(europesays|newsbeep)\.com\b|zmedia\.(twitren\.com|jp)\b|"
    # political keywords often used in "love live"/"Mia Taylor" false positives
    r"\b(amerikkka|charlie ?kirk|D(emocrats?|JT)\b|epstein|GOP\b|hegseth|isis\b|"
    r"MAGAs?\b|netanyahu|R(epublicans?|FK)|trumps?\b|uspolitics)|"
    # Gaza war victim fundraiser spam
    r"a(b(ed|delfattah)|mal\b)|ABD-GFM|GFM-ABD|mahmo?u?d|even (\$5|5 dollars)|"
    r"chuffed\.org|tinyurl\.com/[\w\-]*(a(boamro|moon)|moh)|"
    r"^(H(ey|i|ello)|True) .+?(\n+|, ).+(pi?n+e?d ?post|Donate, )\b|"
    r"^Hi \S+\n.+\n@[a-z0-9\-]+\.|\b, @([a-z0-9\-]+\.)+[a-z]+ \u2014\n|"
    # Jel Kawasaki bot posts
    r"\[商品リンク\]|"
    # "Buy Anything From Amazon" spam
    r"zort\.my/|"
    # NSFW keywords
    r"bds&?m|c(am ?girl|haturbate|ock(s|\b)|um(ming|shot)?([^a-z]|\b))|di(aper|ck|ldo)|"
    r"fansly|(futanar|henta)i|jock[sa]traps?|n(ude|ipple)|p(e(do|nis)|regnant)|"
    r"s(ex([^a-z]|\b)|lut)|([^a-z]|\b)R-?18|えっち|ちくび|おちんちん|ふたなり)|#("
    # NSFW hashtags
    r"ecchi|nsfw|porn|"
    # moths with species names containing "liella" substring
    r"teammoth|"
    # some general creative writing hashtag
    r"vss365\b)|"
    # @*ousama*.bsky.social (posts by @estheking.bsky.social and alts)
    r"@[a-z\-]+ousama[a-z\-]*\.bsky\.social\b",
    re.IGNORECASE,
)

# Prepopulate user list with only @lovelivenews.bsky.social just in case loading from
# file didn't work
LOVELIVENEWS_BSKY_SOCIAL = "did:plc:yfmm2mamtdjxyp4pbvdigpin"
DEDICATED_USERS = set({LOVELIVENEWS_BSKY_SOCIAL})
DEDICATED_USERS_MEDIA_ONLY: set[str] = set()

MMMINAMI_BSKY_SOCIAL = "did:plc:vgygtg6ozeaudtzilxihgpca"
NIGAI58_BSKY_SOCIAL = "did:plc:danvhqwcktfn47vhuh77kn2z"
SPLATER765_BSKY_SOCIAL = "did:plc:7zsqikdjppjczb6cfc3bmse6"
VANILLAKUNIKIDA_BSKY_SOCIAL = "did:plc:dajx3rdhbsxeyc6epbm6zxr7"
_2SK2SK_BSKY_SOCIAL = "did:plc:v6a5hd6xzfwyhkliateldpin"

IGNORE_USERS: set[str] = set()
SCARLETRHAPSODY_COM = "did:plc:ohuf5ynr747r2dorqsefh6xt"
SOLOVON_DIDS = set(
    {
        "did:plc:dvxbc7qhvo7c2vf3pmzmswd6",  # Solovon.dill.burggit.moe.ap.brid.gy
        "did:plc:acpa7qar35ghknhdtpoljwfe",  # Solovon.shota.house.ap.brid.gy
    }
)

uri = config.LOVELIVE_URI
dedicated_userlist_uri = config.LOVELIVE_INCLUDE_LIST_URI
dedicated_userlist_media_only_uri = config.LOVELIVE_MEDIA_INCLUDE_LIST_URI
ignore_list_uri = config.LOVELIVE_IGNORE_LIST_URI


def make_characters_pattern() -> re.Pattern:
    patterns: list[str] = []
    for name in CHARACTER_NAMES:
        first, last, first_last_only = name
        if not first_last_only:
            patterns.append(f"{last} ?{first}")

        patterns.append(f"{first} ?{last}")

    return re.compile(
        f"(?:^|[^@a-z])(?:{'|'.join(patterns)}|"
        r"^(?!.*\b(kong|wario)\b.*).*\bleah kazuno|#leahkazuno|"
        r"\b(?<!heather )midori yamada)\b",
        re.IGNORECASE | re.DOTALL,
    )


CHARACTERS_EN_RE = make_characters_pattern()


def filter(post: dict) -> bool:
    author = post["author"]
    record: PostRecordType = post["record"]
    if author in DEDICATED_USERS or (
        author in DEDICATED_USERS_MEDIA_ONLY and post_has_media_embeds(record)
    ):
        return True

    if author in IGNORE_USERS or author in SOLOVON_DIDS:
        return False

    # Don't add posts that quote an ignored user's post and/or is a reply to ignored user
    quoted_post_or_reply_parent_uri = ""
    if isinstance(record.embed, models.AppBskyEmbedRecord.Main):
        quoted_post_or_reply_parent_uri = record.embed.record.uri
    elif isinstance(record.embed, models.AppBskyEmbedRecordWithMedia.Main):
        quoted_post_or_reply_parent_uri = record.embed.record.record.uri
    elif record.reply is not None:
        quoted_post_or_reply_parent_uri = record.reply.parent.uri

    if (
        quoted_post_or_reply_parent_uri
        and quoted_post_or_reply_parent_uri.split("/")[2] in IGNORE_USERS
    ):
        return False

    all_texts = "\n".join(get_post_texts(record))
    if not all_texts:
        return False

    if record.reply and (
        ": Kasumi Nakasu's Adorable Pillow Dive" in all_texts
        or ": Anime Hand Touching Globe" in all_texts
        or ": Love Live Grabby" in all_texts
    ):
        # Too many posts with either GIF replying to NSFW posts
        return False

    def has_match(pattern: re.Pattern) -> bool:
        return pattern.search(all_texts) is not None

    all_texts_lower = all_texts.lower()

    # Tuple of tuples containing just 2 bools: 1st bool for keyword match, 2nd bool
    # for false positive match
    #
    # If there is a (True, False) tuple, post gets added to feed unless the 2nd set
    # of checks below (`to_be_added`) ends up being False.
    #
    # If there is a (True, True) tuple but no (True, False) tuples and `to_be_added`
    # is False, it gets logged as a likely false positive but not added to feed.
    #
    # Post will always be added if `to_be_added` is True or skipped if otherwise.
    hit_fake_results = (
        (has_match(LOVELIVE_NAME_EN_RE), has_match(EXCLUDE_RE)),
        ("ラブライブ" in all_texts, has_match(FAKE_RABURAIBU)),
        (
            has_match(SCHOOL_IDOL_RE),
            (has_match(FAKE_SCHOOL_IDOL_RE) or author == SCARLETRHAPSODY_COM),
        ),
        ("スクフェス" in all_texts, has_match(FAKE_SUKUFEST_RE)),
        (
            "スクスタ" in all_texts or "スクミュ" in all_texts,
            has_match(FAKE_SUKUSTA_SUKUMYU_RE),
        ),
        (has_match(A_RISE_RE), has_match(FAKE_A_RISE_RE)),
        (has_match(SOLDIER_GAME_RE), has_match(FAKE_SOLDIER_GAME_RE)),
        (has_match(YOU_WATANABE_RE), has_match(FAKE_YOU_WATANABE_RE)),
        (has_match(WATANABE_YOU_RE), has_match(FAKE_WATANABE_YOU_RE)),
        (
            has_match(YOHANE_RE),
            has_match(FAKE_YOHANE_RE)
            or (
                # Skip replies (usually by @kanto141.bsky.social) that say "Hi Yohane"
                record.reply is not None
                and has_match(HI_YOHANE_RE)
            ),
        ),
        (has_match(GKSS_RE), has_match(FAKE_GKSS_RE)),
        (
            "mia taylor" in all_texts_lower or "miataylor" in all_texts_lower,
            has_match(FAKE_MIA_TAYLOR_RE),
        ),
        ("liella" in all_texts_lower, has_match(FAKE_LIELLA_RE)),
        ("クーカー" in all_texts, has_match(FAKE_KUUKAA_RE)),
        (
            "catchu" in all_texts_lower,
            not has_match(CATCHU_RE) or has_match(FAKE_CATCHU_RE),
        ),
        (has_match(SUNNYPA_RE), has_match(FAKE_SUNNYPA_RE)),
        (
            "ren hazuki" in all_texts_lower or "renhazuki" in all_texts_lower,
            has_match(FAKE_REN_HAZUKI_RE),
        ),
        ("リンクラ" in all_texts, has_match(FAKE_RINKURA_RE)),
        ("lttf" in all_texts_lower, has_match(FAKE_LTTF_RE)),
        ("ai scream" in all_texts_lower, has_match(FAKE_AI_SCREAM_RE)),
    )

    # The 2nd round of checks ultimately decides which posts will be added to the feed
    to_be_added = has_match(BAD_KEYWORDS_RE) is False and (
        (True, False) in hit_fake_results
        or any(
            (
                has_match(LOVELIVE_RE),
                has_match(CHARACTERS_EN_RE),
                post_has_media_embeds(record)
                and (
                    (author == NIGAI58_BSKY_SOCIAL and "ちゃん" in all_texts)
                    or (author == MMMINAMI_BSKY_SOCIAL and "うみこと" in all_texts)
                    or (
                        author == VANILLAKUNIKIDA_BSKY_SOCIAL
                        and has_match(VANILLAKUNIKIDA_RE)
                    )
                    or (author == _2SK2SK_BSKY_SOCIAL and "寝ろ" in all_texts)
                ),
                (
                    author == SPLATER765_BSKY_SOCIAL
                    and all_texts_lower.strip().endswith("everyone!!")
                ),
            )
        )
    )

    if (
        to_be_added is False
        and (True, True) in hit_fake_results
        and "スプリンクラー" not in all_texts  # too many false positives to log
        and "catchup" not in all_texts_lower  # too many false positives to log
    ):
        log_post(
            post,
            style("Skipped likely false positive post", fg="green", bold=True),
            logger=logger,
        )

    return to_be_added
