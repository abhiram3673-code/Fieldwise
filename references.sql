-- Fieldwise scientific defaults, revision 1. VWC is in percent, not fractions.
CREATE TABLE sources (
    id TEXT PRIMARY KEY NOT NULL, title TEXT NOT NULL, url TEXT NOT NULL,
    scope TEXT NOT NULL
);
INSERT INTO sources VALUES
('kc','FAO-56, Table 12','https://www.fao.org/4/x0490e/x0490e0b.htm',
 'Single crop coefficients under standard conditions. Initial values use crop groups. End values are Fieldwise selections within the listed ranges.'),
('roots','FAO-56, Table 22','https://www.fao.org/4/x0490e/x0490e0e.htm',
 'Depletion fraction at crop demand near 5 mm/day and typical maximum effective rooting depth. Fieldwise uses a fixed fraction and the user-entered depth.'),
('water','IAEA TCS-30, Table 1.1','https://www-pub.iaea.org/MTCD/Publications/PDF/TCS-30_web.pdf#page=13',
 'Typical field capacity and wilting point converted from volume fractions to percentages. Local measurements may differ.'),
('model','Fieldwise v3.2 assumptions','https://github.com/abhiram3673-code/Fieldwise/tree/a7ed26ac2083ba4619dcd24ff36e6107d336d2f2',
 'Illustrative thermal growth curves, intake, drainage and saturation. Older profiles also retain the original moisture limits.');

CREATE TABLE crop_parameters (
    name TEXT PRIMARY KEY NOT NULL, variety TEXT NOT NULL,
    kc_initial REAL NOT NULL, kc_mid REAL NOT NULL, kc_end REAL NOT NULL,
    end_low REAL NOT NULL, end_high REAL NOT NULL,
    depletion REAL NOT NULL CHECK(depletion > 0 AND depletion < 1),
    root_min_cm INTEGER NOT NULL, root_max_cm INTEGER NOT NULL,
    kc_source TEXT NOT NULL REFERENCES sources(id) DEFAULT 'kc',
    root_source TEXT NOT NULL REFERENCES sources(id) DEFAULT 'roots',
    CHECK(kc_initial > 0 AND kc_mid > 0 AND end_low > 0 AND kc_end BETWEEN end_low AND end_high),
    CHECK(root_min_cm > 0 AND root_max_cm >= root_min_cm)
);
INSERT INTO crop_parameters(name,variety,kc_initial,kc_mid,kc_end,end_low,end_high,depletion,root_min_cm,root_max_cm) VALUES
('Tomato','Tomato',0.60,1.15,0.80,0.70,0.90,0.40,70,150),
('Maize','Field maize for grain',0.30,1.20,0.55,0.35,0.60,0.55,100,170),
('Wheat','Spring wheat',0.30,1.15,0.35,0.25,0.40,0.55,100,150);

CREATE TABLE growth_assumptions (
    crop TEXT PRIMARY KEY NOT NULL REFERENCES crop_parameters(name),
    base_c REAL NOT NULL, g1 INTEGER NOT NULL, g2 INTEGER NOT NULL,
    g3 INTEGER NOT NULL, g4 INTEGER NOT NULL,
    source TEXT NOT NULL REFERENCES sources(id),
    CHECK(0 < g1 AND g1 < g2 AND g2 < g3 AND g3 < g4)
);
INSERT INTO growth_assumptions VALUES
('Tomato',10,250,600,1150,1500,'model'),
('Maize',10,180,600,1150,1550,'model'),
('Wheat',4,300,800,1600,2100,'model');

CREATE TABLE soil_assumptions (
    name TEXT PRIMARY KEY NOT NULL, intake_mm_h REAL NOT NULL CHECK(intake_mm_h>0),
    drainage REAL NOT NULL CHECK(drainage BETWEEN 0 AND 1),
    saturation REAL NOT NULL CHECK(saturation>0 AND saturation<=100),
    source TEXT NOT NULL REFERENCES sources(id)
);
INSERT INTO soil_assumptions VALUES
('Loam',12,0.32,45,'model'),('Sandy loam',24,0.52,39,'model'),('Clay loam',5,0.16,49,'model');

CREATE TABLE soil_parameters (
    revision TEXT NOT NULL, name TEXT NOT NULL REFERENCES soil_assumptions(name),
    fc REAL NOT NULL, wp REAL NOT NULL, source TEXT NOT NULL REFERENCES sources(id),
    PRIMARY KEY(revision,name), CHECK(0 < wp AND wp < fc AND fc < 100)
);
INSERT INTO soil_parameters VALUES
('v1','Loam',27,12,'water'),('v1','Sandy loam',20,8,'water'),('v1','Clay loam',32,14,'water'),
('legacy','Loam',27,12,'model'),('legacy','Sandy loam',21,9,'model'),('legacy','Clay loam',34,19,'model');
PRAGMA user_version = 1;
