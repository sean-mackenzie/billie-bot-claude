# One warm-region candidate of one thermal frame (SW §19.3). Element of ThermalCandidateArray.
float64 centroid_u                    # [px] column
float64 centroid_v                    # [px] row
float64 azimuth                       # [rad] bearing in the thermal optical frame
float64 elevation                     # [rad]
uint32 area                           # [px]
float64 mean_contrast                 # [K] above the frame background
float64 peak_contrast                 # [K]
float64 mean_apparent_temperature     # [degC] apparent (emissivity not corrected)
float64 peak_apparent_temperature     # [degC]
bool persistent                       # overlaps a candidate in the previous valid frame
bool border_contact
