#!/bin/sh
set -e
for f in app.jsx sw.js alerts.js; do
 ./node_modules/.bin/esbuild "$f" --external:/static/* --bundle --minify --format=esm --outfile="static/${f%.*}.js"
done
