from datetime import datetime
import difflib
import hashlib
import os
import shutil
import subprocess


def is_binary_data(data: bytes) -> bool:
  """Check the first 8KB for null bytes or a high ratio of non-text bytes."""
  sample = data[:8192]
  if not sample:
    return False
  if b"\x00" in sample:
    return True
  try:
    sample.decode("utf-8")
    return False
  except UnicodeDecodeError:
    return True


def main():
  raw_path = input(
      "Enter path to file (or drag and drop it here): "
  ).strip()
  clean_path = raw_path.strip("'\"")

  abs_path = os.path.abspath(os.path.expanduser(clean_path))
  rel_path = abs_path.lstrip("/")
  if rel_path.startswith("System/Volumes/Data/"):
    rel_path = rel_path[len("System/Volumes/Data/") :]

  base_name = os.path.basename(abs_path)
  name_only, _ = os.path.splitext(base_name)
  output_dir = os.path.expanduser(f"~/Desktop/recovered_{name_only}_versions")
  os.makedirs(output_dir, exist_ok=True)

  print(f"\nScanning Time Machine backups for: {abs_path}\n")
  try:
    backups = subprocess.check_output(
        ["tmutil", "listbackups"], text=True
    ).splitlines()
  except subprocess.CalledProcessError:
    print("Error running tmutil. Ensure Full Disk Access is enabled.")
    return

  seen_hashes = set()
  prev_lines = None
  prev_size = None

  header = (
      f"{'Backup Snapshot':<22} | {'Last Modified':<19} | "
      f"{'Size':<11} | {'Lines':<6} | {'Diff vs Prev':<14} | Saved File"
  )
  print(header)
  print("-" * len(header) + "-" * 15)

  for backup in backups:
    candidates = [
        os.path.join(backup, "Data", rel_path),
        os.path.join(backup, "Macintosh HD", rel_path),
    ]
    for file_path in candidates:
      if os.path.isfile(file_path):
        with open(file_path, "rb") as f:
          content = f.read()
          file_hash = hashlib.sha256(content).hexdigest()

        if file_hash not in seen_hashes:
          seen_hashes.add(file_hash)
          stat_info = os.stat(file_path)
          current_size = stat_info.st_size
          mod_time = datetime.fromtimestamp(stat_info.st_mtime).strftime(
              "%Y-%m-%d %H:%M:%S"
          )
          size_str = f"{current_size:,} B"

          if is_binary_data(content):
            line_count_str = "-"
            if prev_size is None:
              diff_str = "(initial bin)"
            else:
              delta = current_size - prev_size
              diff_str = f"{delta:+,} B"
          else:
            current_lines = content.decode("utf-8", errors="replace").splitlines()
            line_count_str = str(len(current_lines))
            if prev_lines is None:
              diff_str = "(initial)"
            else:
              added = sum(
                  1
                  for l in difflib.unified_diff(prev_lines, current_lines, n=0)
                  if l.startswith("+") and not l.startswith("+++")
              )
              removed = sum(
                  1
                  for l in difflib.unified_diff(prev_lines, current_lines, n=0)
                  if l.startswith("-") and not l.startswith("---")
              )
              diff_str = f"+{added} / -{removed}"
            prev_lines = current_lines

          prev_size = current_size

          stamp = os.path.basename(backup).replace(".backup", "")
          dest_name = f"{stamp}_{base_name}"
          dest = os.path.join(output_dir, dest_name)

          shutil.copy2(file_path, dest)
          print(
              f"{stamp:<22} | {mod_time:<19} | {size_str:<11} | "
              f"{line_count_str:<6} | {diff_str:<14} | {dest_name}"
          )
        break

  if not seen_hashes:
    print("No backed-up versions found for that path.")
  else:
    print(f"\nDone! Saved {len(seen_hashes)} unique version(s) to: {output_dir}")


if __name__ == "__main__":
  main()
