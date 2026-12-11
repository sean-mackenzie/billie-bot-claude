# Readiness of one capability (SW §29.1). Supporting type, no header.
string MOTION="motion"
string NAVIGATION="navigation"
string RGBD="rgbd"
string THERMAL="thermal"
string ACOUSTIC="acoustic"
string PERSISTENCE="persistence"
string REPORTING="reporting"
string MODE_MANUAL="mode_manual"
string MODE_MISSION="mode_mission"

string capability                     # one of the constants above
bool ready
string[] blocking_reasons
