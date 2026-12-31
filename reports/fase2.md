# Certificación DD · 30 de diciembre de 2026

Comparación contra 4c9ee36. El corte estadístico se mantiene en el 29 de diciembre, hora de Nueva York. El inventario contiene 525 activos NBA y tres candidatos adicionales ESPN. Los siete conflictos de identidad están incluidos en las 38 discrepancias.

| Estado | Antes | Después |
|---|---:|---:|
|CERTIFIED|17|65|
|COUNT_RECONCILED|446|434|
|DISCREPANCY|38|8|
|PARTIAL|16|10|
|PENDING|11|11|
|Debuts verificados|17|508|
|Apariciones|162 465|162 485|
|DD|19 801|19 806|
|Bloques jugador, temporada y fase conciliados|4071/4117|4108/4109|

## Lectura de los expedientes

Cada nombre enlaza a las estadísticas ESPN. El segundo enlace abre la ficha NBA cuando se conoce el ID. Los pares de cifras indican apariciones observadas frente a las publicadas por ESPN. Un acta enlazada permite comprobar la participación. Las exclusiones se aplican solo en la vista efectiva. Se conservan los originales.

El [archivo CC0 de Eoin Moore](https://www.kaggle.com/datasets/eoinamoore/historical-nba-data-and-player-box-scores) permite buscar por ID NBA en PlayerStatistics.csv y Games.csv. Players.csv aporta referencias biográficas adicionales. Se verificaron las altas contra las actas finales de NBA.com. La falta simultánea de una aparición en el archivo y en el acta se usó para revisar excesos de ESPN. Una aparición excluida no prueba por sí sola una lesión, una ausencia de convocatoria ni una causa médica.

Una diferencia entre FROM_YEAR y la temporada del debut deja la carrera parcial aunque el debut esté documentado. Las fechas de nacimiento en conflicto se retienen como datos de sus respectivas fuentes. No se elige automáticamente la fecha más repetida. La plantilla ESPN se conserva como referencia operativa para el siguiente partido. Los conflictos bloquean su proyección.

## DISCREPANCY · 38 expedientes

| Jugador | Evidencia y causa | Estado actual |
|---|---|---|
|[Al Horford](https://www.espn.com/nba/player/stats/_/id/3213) · [NBA](https://www.nba.com/player/201143)|2017-18 REGULAR 71/72. Aparición ausente recuperada [2017-12-31](https://www.nba.com/game/0021700539/box-score).|COUNT_RECONCILED|
|[Andre Drummond](https://www.espn.com/nba/player/stats/_/id/6585) · [NBA](https://www.nba.com/player/203083)|2012-13 REGULAR 59/60. Aparición ausente recuperada [2013-01-29](https://www.nba.com/game/0021200667/box-score).|COUNT_RECONCILED|
|[Anthony Davis](https://www.espn.com/nba/player/stats/_/id/6583) · [NBA](https://www.nba.com/player/203076)|2012-13 REGULAR 63/64. Plantillas incompatibles. ESPN GSW, NBA WAS. La fecha de nacimiento coincide. Aparición ausente recuperada [2013-01-29](https://www.nba.com/game/0021200669/box-score).|DISCREPANCY|
|[Cameron Carr](https://www.espn.com/nba/player/stats/_/id/5113969) · [NBA](https://www.nba.com/player/1643418)|Nacimiento en ESPN 2004-11-21, NBA 2004-11-24, Players.csv 2004-11-21.|DISCREPANCY|
|[Caris LeVert](https://www.espn.com/nba/player/stats/_/id/2991043) · [NBA](https://www.nba.com/player/1627747)|2017-18 REGULAR 70/71. Aparición ausente recuperada [2017-12-31](https://www.nba.com/game/0021700539/box-score).|COUNT_RECONCILED|
|[Damian Lillard](https://www.espn.com/nba/player/stats/_/id/6606) · [NBA](https://www.nba.com/player/203081)|2012-13 REGULAR 81/82. Aparición ausente recuperada [2013-01-29](https://www.nba.com/game/0021200668/box-score).|COUNT_RECONCILED|
|[DeAndre Jordan](https://www.espn.com/nba/player/stats/_/id/3442) · [NBA](https://www.nba.com/player/201599)|2008-09 REGULAR 49/53. 2009-10 REGULAR 69/70. Aparición ausente recuperada [2008-11-22](https://www.nba.com/game/0020800188/box-score). Aparición ausente recuperada [2008-12-17](https://www.nba.com/game/0020800373/box-score). Aparición ausente recuperada [2008-12-19](https://www.nba.com/game/0020800377/box-score). Aparición ausente recuperada [2009-03-20](https://www.nba.com/game/0020801027/box-score). Aparición ausente recuperada [2010-01-24](https://www.nba.com/game/0020900647/box-score).|COUNT_RECONCILED|
|[Dennis Schröder](https://www.espn.com/nba/player/stats/_/id/3032979) · [NBA](https://www.nba.com/player/203471)|2016-17 REGULAR 78/79. Aparición ausente recuperada [2017-01-29](https://www.nba.com/game/0021600711/box-score).|COUNT_RECONCILED|
|[Draymond Green](https://www.espn.com/nba/player/stats/_/id/6589) · [NBA](https://www.nba.com/player/203110)|2012-13 REGULAR 78/79. Plantillas incompatibles. ESPN WAS, NBA GSW. La fecha de nacimiento coincide. Aparición ausente recuperada [2013-01-29](https://www.nba.com/game/0021200666/box-score).|DISCREPANCY|
|[Dru Smith](https://www.espn.com/nba/player/stats/_/id/4066993) · [NBA](https://www.nba.com/player/1630696)|2022-23 REGULAR 17/15. Exceso excluido por falta de participación en dos fuentes [2022-12-17](https://www.nba.com/game/0022200439/box-score). Exceso excluido por falta de participación en dos fuentes [2022-12-26](https://www.nba.com/game/0022200500/box-score).|COUNT_RECONCILED|
|[Jamal Cain](https://www.espn.com/nba/player/stats/_/id/4278572) · [NBA](https://www.nba.com/player/1631288)|2023-24 REGULAR 27/26. Exceso excluido por falta de participación en dos fuentes [2023-12-20](https://www.nba.com/game/0022300366/box-score).|COUNT_RECONCILED|
|[Jamaree Bouyea](https://www.espn.com/nba/player/stats/_/id/4280245) · [NBA](https://www.nba.com/player/1631123)|2023-24 REGULAR 10/9. Exceso excluido por falta de participación en dos fuentes [2023-11-22](https://www.nba.com/game/0022300237/box-score).|COUNT_RECONCILED|
|[James Harden](https://www.espn.com/nba/player/stats/_/id/3992) · [NBA](https://www.nba.com/player/201935)|2023-24 REGULAR 73/72. Exceso excluido por falta de participación en dos fuentes [2023-10-31](https://www.nba.com/game/0022300114/box-score).|COUNT_RECONCILED|
|[Jarred Vanderbilt](https://www.espn.com/nba/player/stats/_/id/4278077) · [NBA](https://www.nba.com/player/1629020)|2018-19 REGULAR 16/17. Aparición ausente recuperada [2019-03-18](https://www.nba.com/game/0021801052/box-score).|COUNT_RECONCILED|
|[Jarrett Allen](https://www.espn.com/nba/player/stats/_/id/4066328) · [NBA](https://www.nba.com/player/1628386)|2017-18 REGULAR 71/72. Aparición ausente recuperada [2017-12-31](https://www.nba.com/game/0021700539/box-score).|COUNT_RECONCILED|
|[Jaylen Brown](https://www.espn.com/nba/player/stats/_/id/3917376) · [NBA](https://www.nba.com/player/1627759)|2017-18 REGULAR 69/70. Aparición ausente recuperada [2017-12-31](https://www.nba.com/game/0021700539/box-score).|COUNT_RECONCILED|
|[Jayson Tatum](https://www.espn.com/nba/player/stats/_/id/4065648) · [NBA](https://www.nba.com/player/1628369)|2017-18 REGULAR 79/80. Aparición ausente recuperada [2017-12-31](https://www.nba.com/game/0021700539/box-score).|COUNT_RECONCILED|
|[Jevon Carter](https://www.espn.com/nba/player/stats/_/id/3133635) · [NBA](https://www.nba.com/player/1628975)|2022-23 REGULAR 81/82. El archivo también arroja 81. En el [WAS–MIL del 4 de abril](https://www.nba.com/game/0022201179/box-score) la ficha pública no incluye a Carter. El origen exacto del 82.º registro sigue abierto. Fecha rectificada sin sumar otra aparición [2020-02-29](https://www.nba.com/game/0021900894/box-score).|DISCREPANCY|
|[Jimmy Butler III](https://www.espn.com/nba/player/stats/_/id/6430) · [NBA](https://www.nba.com/player/202710)|2011-12 PLAYOFFS 1/3. 2011-12 REGULAR 39/42. Aparición ausente recuperada [2012-04-02](https://www.nba.com/game/0021100786/box-score). Aparición ausente recuperada [2012-04-05](https://www.nba.com/game/0021100813/box-score). Aparición ausente recuperada [2012-04-08](https://www.nba.com/game/0021100835/box-score). Aparición ausente recuperada [2012-05-06](https://www.nba.com/game/0041100104/box-score). Aparición ausente recuperada [2012-05-10](https://www.nba.com/game/0041100106/box-score).|COUNT_RECONCILED|
|[Johnny Furphy](https://www.espn.com/nba/player/stats/_/id/5157066) · [NBA](https://www.nba.com/player/1642277)|Nacimiento en ESPN 2004-12-07, NBA 2004-12-08, Players.csv 2004-12-08.|DISCREPANCY|
|[Kevin Durant](https://www.espn.com/nba/player/stats/_/id/3202) · [NBA](https://www.nba.com/player/201142)|2012-13 REGULAR 80/81. Aparición ausente recuperada [2012-12-25](https://www.nba.com/game/0021200407/box-score).|COUNT_RECONCILED|
|[Klay Thompson](https://www.espn.com/nba/player/stats/_/id/6475) · [NBA](https://www.nba.com/player/202691)|2012-13 REGULAR 81/82. Aparición ausente recuperada [2013-01-29](https://www.nba.com/game/0021200666/box-score).|COUNT_RECONCILED|
|[Kristaps Porziņģis](https://www.espn.com/nba/player/stats/_/id/3102531) · [NBA](https://www.nba.com/player/204001)|2016-17 REGULAR 65/66. Plantillas incompatibles. ESPN WAS, NBA GSW. La fecha de nacimiento coincide. Aparición ausente recuperada [2017-01-29](https://www.nba.com/game/0021600711/box-score).|DISCREPANCY|
|[Kyrie Irving](https://www.espn.com/nba/player/stats/_/id/6442) · [NBA](https://www.nba.com/player/202681)|2012-13 REGULAR 58/59. 2017-18 REGULAR 59/60. Aparición ausente recuperada [2013-01-29](https://www.nba.com/game/0021200666/box-score). Aparición ausente recuperada [2017-12-31](https://www.nba.com/game/0021700539/box-score).|COUNT_RECONCILED|
|[LeBron James](https://www.espn.com/nba/player/stats/_/id/1966) · [NBA](https://www.nba.com/player/2544)|2012-13 REGULAR 75/76. Aparición ausente recuperada [2012-12-25](https://www.nba.com/game/0021200407/box-score).|COUNT_RECONCILED|
|[Marcus Smart](https://www.espn.com/nba/player/stats/_/id/2990992) · [NBA](https://www.nba.com/player/203935)|2017-18 REGULAR 53/54. Aparición ausente recuperada [2017-12-31](https://www.nba.com/game/0021700539/box-score).|COUNT_RECONCILED|
|[Mike Conley](https://www.espn.com/nba/player/stats/_/id/3195) · [NBA](https://www.nba.com/player/201144)|2011-12 REGULAR 61/62. Aparición ausente recuperada [2011-12-28](https://www.nba.com/game/0021100027/box-score).|COUNT_RECONCILED|
|[Moses Moody](https://www.espn.com/nba/player/stats/_/id/4432171) · [NBA](https://www.nba.com/player/1630541)|Plantillas incompatibles. ESPN WAS, NBA GSW. La fecha de nacimiento coincide.|DISCREPANCY|
|[Paul George](https://www.espn.com/nba/player/stats/_/id/4251) · [NBA](https://www.nba.com/player/202331)|2013-14 REGULAR 79/80. Aparición ausente recuperada [2013-11-27](https://www.nba.com/game/0021300215/box-score). Fecha rectificada sin sumar otra aparición [2020-02-28](https://www.nba.com/game/0021900886/box-score).|COUNT_RECONCILED|
|[Robert Williams III](https://www.espn.com/nba/player/stats/_/id/4066211) · [NBA](https://www.nba.com/player/1629057)|2018-19 REGULAR 31/32. Aparición ausente recuperada [2018-12-01](https://www.nba.com/game/0021800335/box-score).|COUNT_RECONCILED|
|[Ron Harper Jr.](https://www.espn.com/nba/player/stats/_/id/4397251) · [NBA](https://www.nba.com/player/1631199)|2023-24 REGULAR 3/1. Exceso excluido por falta de participación en dos fuentes [2024-01-05](https://www.nba.com/game/0022300492/box-score). Exceso excluido por falta de participación en dos fuentes [2024-01-09](https://www.nba.com/game/0022300516/box-score).|COUNT_RECONCILED|
|[Stephen Curry](https://www.espn.com/nba/player/stats/_/id/3975) · [NBA](https://www.nba.com/player/201939)|2011-12 REGULAR 25/26. Aparición ausente recuperada [2012-02-29](https://www.nba.com/game/0021100516/box-score).|COUNT_RECONCILED|
|[Taurean Prince](https://www.espn.com/nba/player/stats/_/id/2990962) · [NBA](https://www.nba.com/player/1627752)|2016-17 REGULAR 58/59. Aparición ausente recuperada [2017-01-29](https://www.nba.com/game/0021600711/box-score).|COUNT_RECONCILED|
|[Tim Hardaway Jr.](https://www.espn.com/nba/player/stats/_/id/2528210) · [NBA](https://www.nba.com/player/203501)|2016-17 REGULAR 78/79. Aparición ausente recuperada [2017-01-29](https://www.nba.com/game/0021600711/box-score).|COUNT_RECONCILED|
|[Tobias Harris](https://www.espn.com/nba/player/stats/_/id/6440) · [NBA](https://www.nba.com/player/202699)|2011-12 REGULAR 41/42. 2012-13 REGULAR 54/55. Aparición ausente recuperada [2012-01-28](https://www.nba.com/game/0021100288/box-score). Aparición ausente recuperada [2013-01-29](https://www.nba.com/game/0021200667/box-score).|COUNT_RECONCILED|
|[Trey Lyles](https://www.espn.com/nba/player/stats/_/id/3136196) · [NBA](https://www.nba.com/player/1626168)|2018-19 REGULAR 63/64. Aparición ausente recuperada [2019-03-16](https://www.nba.com/game/0021801040/box-score).|COUNT_RECONCILED|
|[Tyrese Maxey](https://www.espn.com/nba/player/stats/_/id/4431678) · [NBA](https://www.nba.com/player/1630178)|2020-21 REGULAR 60/61. Aparición ausente recuperada [2021-03-25](https://www.nba.com/game/0022000681/box-score).|COUNT_RECONCILED|
|[Zach Edey](https://www.espn.com/nba/player/stats/_/id/4600663) · [NBA](https://www.nba.com/player/1641744)|Nacimiento en ESPN 2002-03-14, NBA 2002-05-14, Players.csv 2002-05-14.|DISCREPANCY|

## PARTIAL · 16 expedientes

| Jugador | Evidencia y causa | Estado actual |
|---|---|---|
|[Ben Simmons](https://www.espn.com/nba/player/stats/_/id/3907387) · [NBA](https://www.nba.com/player/1627732)|FROM_YEAR 2016, debut acreditado [ 2017-10-18 ](https://www.nba.com/game/0021700006/box-score). No se infiere una temporada a cero.|PARTIAL|
|[Brandon Williams](https://www.espn.com/nba/player/stats/_/id/4397040) · [NBA](https://www.nba.com/player/1630314)|2023-24 PLAYOFFS sin total ESPN de referencia. Exceso excluido por falta de participación en dos fuentes [2024-05-26](https://www.nba.com/game/0042300313/box-score).|COUNT_RECONCILED|
|[Chet Holmgren](https://www.espn.com/nba/player/stats/_/id/4433255) · [NBA](https://www.nba.com/player/1631096)|FROM_YEAR 2022, debut acreditado [ 2023-10-25 ](https://www.nba.com/game/0022300070/box-score). No se infiere una temporada a cero. DD corregido con el acta [2025-12-29](https://www.nba.com/game/0022500455/box-score).|PARTIAL|
|[Colin Castleton](https://www.espn.com/nba/player/stats/_/id/4397204) · [NBA](https://www.nba.com/player/1630658)|2023-24 PLAYOFFS sin total ESPN de referencia. Exceso excluido por falta de participación en dos fuentes [2024-04-25](https://www.nba.com/game/0042300153/box-score).|COUNT_RECONCILED|
|[Collin Gillespie](https://www.espn.com/nba/player/stats/_/id/4278585) · [NBA](https://www.nba.com/player/1631221)|2023-24 PLAYOFFS sin total ESPN de referencia. FROM_YEAR 2022, debut acreditado [ 2023-10-24 ](https://www.nba.com/game/0022300061/box-score). No se infiere una temporada a cero. Exceso excluido por falta de participación en dos fuentes [2024-04-25](https://www.nba.com/game/0042300153/box-score). Exceso excluido por falta de participación en dos fuentes [2024-05-12](https://www.nba.com/game/0042300234/box-score).|PARTIAL|
|[DaRon Holmes II](https://www.espn.com/nba/player/stats/_/id/4433607) · [NBA](https://www.nba.com/player/1641747)|FROM_YEAR 2024, debut acreditado [ 2025-10-25 ](https://www.nba.com/game/0022500104/box-score). No se infiere una temporada a cero.|PARTIAL|
|[Jay Huff](https://www.espn.com/nba/player/stats/_/id/4065731) · [NBA](https://www.nba.com/player/1630643)|2023-24 PLAYOFFS sin total ESPN de referencia. Exceso excluido por falta de participación en dos fuentes [2024-04-25](https://www.nba.com/game/0042300153/box-score). Exceso excluido por falta de participación en dos fuentes [2024-05-12](https://www.nba.com/game/0042300234/box-score).|COUNT_RECONCILED|
|[Jaylen Clark](https://www.espn.com/nba/player/stats/_/id/4432247) · [NBA](https://www.nba.com/player/1641740)|2023-24 PLAYOFFS sin total ESPN de referencia. FROM_YEAR 2023, debut acreditado [ 2025-01-09 ](https://www.nba.com/game/0022400519/box-score). No se infiere una temporada a cero. Exceso excluido por falta de participación en dos fuentes [2024-05-12](https://www.nba.com/game/0042300234/box-score). Exceso excluido por falta de participación en dos fuentes [2024-05-26](https://www.nba.com/game/0042300313/box-score).|PARTIAL|
|[Joel Embiid](https://www.espn.com/nba/player/stats/_/id/3059318) · [NBA](https://www.nba.com/player/203954)|FROM_YEAR 2014, debut acreditado [ 2016-10-26 ](https://www.nba.com/game/0021600011/box-score). No se infiere una temporada a cero.|PARTIAL|
|[Jordan Miller](https://www.espn.com/nba/player/stats/_/id/4396818) · [NBA](https://www.nba.com/player/1641757)|2023-24 PLAYOFFS sin total ESPN de referencia. Exceso excluido por falta de participación en dos fuentes [2024-04-23](https://www.nba.com/game/0042300172/box-score).|COUNT_RECONCILED|
|[Kevin McCullar Jr.](https://www.espn.com/nba/player/stats/_/id/4411057)|Solo ESPN en el inventario activo. Players.csv sugiere ID 1641755 por nombre y nacimiento. Falta confirmación de alta en la plantilla NBA.|PARTIAL|
|[Lawson Lovering](https://www.espn.com/nba/player/stats/_/id/4596528)|Solo ESPN en el inventario activo. Players.csv sugiere ID 1643133 por nombre y nacimiento. Falta confirmación de alta en la plantilla NBA.|PARTIAL|
|[Michael Porter Jr.](https://www.espn.com/nba/player/stats/_/id/4278104) · [NBA](https://www.nba.com/player/1629008)|FROM_YEAR 2018, debut acreditado [ 2019-10-31 ](https://www.nba.com/game/0021900067/box-score). No se infiere una temporada a cero. Fecha rectificada sin sumar otra aparición [2020-02-28](https://www.nba.com/game/0021900886/box-score).|PARTIAL|
|[Nikola Topić](https://www.espn.com/nba/player/stats/_/id/5159925) · [NBA](https://www.nba.com/player/1642260)|FROM_YEAR 2024, debut acreditado [ 2026-02-12 ](https://www.nba.com/game/0022500789/box-score). No se infiere una temporada a cero.|PARTIAL|
|[Oscar Tshiebwe](https://www.espn.com/nba/player/stats/_/id/4432827) · [NBA](https://www.nba.com/player/1631131)|2023-24 PLAYOFFS sin total ESPN de referencia. Exceso excluido por falta de participación en dos fuentes [2024-05-17](https://www.nba.com/game/0042300216/box-score).|COUNT_RECONCILED|
|[Quenton Jackson](https://www.espn.com/nba/player/stats/_/id/4592829) · [NBA](https://www.nba.com/player/1631245)|2023-24 PLAYOFFS sin total ESPN de referencia. Exceso excluido por falta de participación en dos fuentes [2024-05-17](https://www.nba.com/game/0042300216/box-score).|COUNT_RECONCILED|

## PENDING · 11 expedientes

| Jugador | Evidencia y causa | Estado actual |
|---|---|---|
|[AK Okereke](https://www.espn.com/nba/player/stats/_/id/5114350)|Solo ESPN en el inventario activo. Players.csv sugiere ID 1643758 por nombre y nacimiento. Falta confirmación de alta en la plantilla NBA. Sin aparición válida en hoopR ni total individual publicado por ESPN al corte. El alta en plantilla no acredita un partido.|PENDING|
|[Arthur Kaluma](https://www.espn.com/nba/player/stats/_/id/4433599) · [NBA](https://www.nba.com/player/1641751)|Sin aparición válida en hoopR ni total individual publicado por ESPN al corte. El alta en plantilla no acredita un partido.|PENDING|
|[Henri Veesaar](https://www.espn.com/nba/player/stats/_/id/5105571) · [NBA](https://www.nba.com/player/1643539)|Sin aparición válida en hoopR ni total individual publicado por ESPN al corte. El alta en plantilla no acredita un partido.|PENDING|
|[Izaiyah Nelson](https://www.espn.com/nba/player/stats/_/id/5107251) · [NBA](https://www.nba.com/player/1643593)|Sin aparición válida en hoopR ni total individual publicado por ESPN al corte. El alta en plantilla no acredita un partido.|PENDING|
|[Jayden Quaintance](https://www.espn.com/nba/player/stats/_/id/5101845) · [NBA](https://www.nba.com/player/1643519)|Sin aparición válida en hoopR ni total individual publicado por ESPN al corte. El alta en plantilla no acredita un partido.|PENDING|
|[Kylan Boswell](https://www.espn.com/nba/player/stats/_/id/4684269) · [NBA](https://www.nba.com/player/1643573)|Sin aparición válida en hoopR ni total individual publicado por ESPN al corte. El alta en plantilla no acredita un partido.|PENDING|
|[Michael Ajayi](https://www.espn.com/nba/player/stats/_/id/5176517) · [NBA](https://www.nba.com/player/1642369)|Sin aparición válida en hoopR ni total individual publicado por ESPN al corte. El alta en plantilla no acredita un partido.|PENDING|
|[Richie Saunders](https://www.espn.com/nba/player/stats/_/id/5105462) · [NBA](https://www.nba.com/player/1643563)|Sin aparición válida en hoopR ni total individual publicado por ESPN al corte. El alta en plantilla no acredita un partido.|PENDING|
|[Tarik Biberović](https://www.espn.com/nba/player/stats/_/id/5148538) · [NBA](https://www.nba.com/player/1641844)|ESPN Stats respondió 404. Sin apariciones elegibles en hoopR ni en el archivo NBA.|PENDING|
|[Thomas Sorber](https://www.espn.com/nba/player/stats/_/id/5061603) · [NBA](https://www.nba.com/player/1642850)|La fila del [1 de marzo](https://www.nba.com/game/0022500876/box-score) tiene minutos cero y equipos sin ID. El acta no acredita participación. Sin otra aparición elegible.|PENDING|
|[Ugonna Onyenso](https://www.espn.com/nba/player/stats/_/id/5037878) · [NBA](https://www.nba.com/player/1642391)|Sin aparición válida en hoopR ni total individual publicado por ESPN al corte. El alta en plantilla no acredita un partido.|PENDING|

## Otros hallazgos

Se rectificaron 29 fechas de febrero de 2020 al enlazar el mismo jugador, equipos, sede y DD en días adyacentes. No se sumaron apariciones por este motivo. Dos DD negativos pasaron a positivos tras comparar los registros de [Karl-Anthony Towns](https://www.nba.com/game/0021501192/box-score) y [Chet Holmgren](https://www.nba.com/game/0022500455/box-score).

Las fichas tradicionales de NBA.com muestran solo partidos recientes. El CDN directo devolvió acceso denegado en esta ejecución. La combinación de archivo público y páginas de actas finales permite verificación dirigida sin credenciales. No se han descargado todas las actas históricas de la liga. Los registros externos tampoco son garantía de independencia editorial entre todos los proveedores.
