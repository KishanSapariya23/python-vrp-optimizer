Medium VRP Dataset - Denver Delivery

Files:
- denver_delivery_45.csv
- denver_delivery_45_config.json

Rows including depot: 46
Customer stops: 45
Total demand: 397
Vehicles: 6
Vehicle capacity: 75

Purpose:
This medium-size dataset is easier to compare across Python, GAMS, MATLAB, or Excel.
It uses the same required columns as your Python model:
id, name, lat, lon, demand

Run:
python solve_libraries.py --config denver_delivery_45_config.json
