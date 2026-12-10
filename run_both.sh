#!/bin/bash
set -e

EXPERIMENT_SCRIPT="./fixed_packet_thg.sh"   # adjust if needed

# # Run: no UPF subscriber
# echo "=== Running experiment: ees_0_optimal_${i} (no subscriber) ==="
# $EXPERIMENT_SCRIPT "packet_fixed_r8_0s" no

# Run: with UPF subscriber
# echo "=== Running experiment: ees_1_optimal_${i} (with subscriber) ==="
# $EXPERIMENT_SCRIPT "packet_fixed_r8_1s" yes

for i in {1..3}; do
    echo "=== Running experiment: ees_1_optimal_${i} (with subscriber) ==="
    $EXPERIMENT_SCRIPT "packet_fixed_r${i}_1s_queue_600s" yes
done

echo "=== All runs completed ==="
