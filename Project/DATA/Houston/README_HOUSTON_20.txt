Houston 20-Node VRP Benchmark Package

Scenario:
Medical supply delivery from one Houston depot to 19 customer stops.

Files:
1. houston_medical_delivery_20_python.csv
   Use this directly in your Python OR-Tools routing model.

2. houston_20_python_config_haversine_compare.json
   Python config using haversine distance. Use for comparison with GAMS/MATLAB matrix.

3. houston_20_python_config_osrm_roads.json
   Python config using OSRM road-distance routing. More realistic, but results may differ from GAMS/MATLAB unless they use the same road-distance matrix.

4. houston_20_nodes_for_gams_matlab.csv
   Node IDs, names, demand, and zone.

5. houston_20_distance_matrix_km_square.csv
   Square NxN distance matrix in kilometers. Best for MATLAB.

6. houston_20_distance_matrix_long.csv
   Long format from,to,distance_km,distance_m. Best for GAMS.

7. houston_20_vehicles.csv
   Vehicle capacities.

Data summary:
- Total rows including depot: 20
- Customer stops: 19
- Total customer demand: 213
- Total vehicle capacity: 280

Important:
Python using haversine and GAMS/MATLAB using supplied haversine matrix should be comparable.
Python using OSRM roads can give different routes/costs because road distance is different from straight-line distance.
