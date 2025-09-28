#!/bin/bash
set -e
echo "Building Python gRPC stubs and Go server..."
python3 python_client/build_stubs_and_go.py

