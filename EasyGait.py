'''
EasyGait :

@Author : Kai-Tang Tseng

@LastUpdate : 12/17/2026

@UpdateLog:

* 6/23/26 : Developed the core structure of EasyGait.  Incorporating convertion ratio logic by getting pixel distance and user define real world distance. Takes three points to denote the coordinate and frame of hindpaw movements on each leg to output stride length and speed. The program is implemented with assistance of Gemini AI.

* 6/24/26 : Added the feature to remove the last points (for editing ability for misclicks). Within a folder, save all the different MUID (videos) within the same .csv file, different rows indicating different MUID.

* 7/7/26 : Added Base-Of-Support (Stride Width) calculations. (This include only the y-coordinate calculation due to accounting that with tunnel design, the mice can only move in one direction.)

* 7/20/26 : Added a pause after inputting points and require the user the press "ENTER" before moving onto the next step.

* 8/3/26 : Added dynamic point-count per hind paw, replacing the previous hardcoded 3-point limit per side. Users can now determine how many paw coordinates are collected for analysis. Increasing the number of points allows more strides to contribute to the average gait parameters. Default / Minimum value is 3 points per side.

* 8/4/26 : Added TkMessageBox instruction prompts when the maximum required point count for a hind paw is reached. If points are removed and the maximum count is reached again, the instruction prompt will reappear.

* 8/8/26 : Added .csv output of plotted coordinates and output a .jpg file with the coordinates overlayed with first frame.

* 10/16/26 : Added more dynamic frame resize instead of hard-coded fixed frame resize.

* 12/11/26 : Fixed naming conventions from Base-Of-Support to Stride Width.

* 12/17/26 : Added calibration loading (with "L" key). This can load a .csv file that is generated for every new calibration and can extract the original point's location and real world distance and save them within EasyGait calculation / trajectory overlays.
'''

import cv2
import os
import math
import pandas as pd
import tkinter as tk
from tkinter import filedialog
from tkinter import simpledialog
import tkinter.messagebox as tkMessageBox

# Global Variables for Tracking State
clicked_points = []  # Stores the coordinates (spatial) and the specific frame (temporal) of each clicked points.
current_stage = "CALIBRATION"  # Stages: CALIBRATION, HIND_RIGHT, HIND_LEFT, DONE
frame_idx = 0  # Shared the current frame with mouse_callback functions.

# Dynamic thresholds set by user at runtime (defaulting to 3 points per side)
pts_per_side = 3
max_right_idx = 2 + 3       # Calibration takes indices 0, 1 -> Right starts at index 2
max_left_idx = 2 + 3 + 3   # Left starts immediately after Right

# This functions specify that in the event of a mice click, it saves the coordinate and the frame within clicked_points.
def mouse_callback(event, x, y, flags, param):
    global clicked_points, current_stage, frame_idx, pts_per_side, max_right_idx, max_left_idx
    if event == cv2.EVENT_LBUTTONDOWN:
        if current_stage == "CALIBRATION" and len(clicked_points) < 2:
            clicked_points.append((x, y, frame_idx))
            if len(clicked_points) == 2:
                print("Calibration points captured. Press ENTER to confirm real distance.")
        elif current_stage == "HIND_RIGHT" and len(clicked_points) < max_right_idx:
            clicked_points.append((x, y, frame_idx))
            print(f"Captured Hind Right Print #{len(clicked_points) - 2} at frame {frame_idx}")
        elif current_stage == "HIND_LEFT" and len(clicked_points) < max_left_idx:
            clicked_points.append((x, y, frame_idx))
            print(f"Captured Hind Left Print #{len(clicked_points) - max_right_idx} at frame {frame_idx}")


def load_calibration_from_csv():
    """Load calibration points and real-world distance from a CSV file."""
    csv_path = filedialog.askopenfilename(
        title="Select Calibration CSV File",
        filetypes=[("CSV files", "*.csv"), ("All files", "*.*")]
    )
    if not csv_path:
        return None

    df = pd.read_csv(csv_path)
    if df.empty:
        return None

    if {"Cal_Index_1", "Cal_Index_2", "Real_World_Distance_cm"}.issubset(df.columns):
        row = df.iloc[0]
        pt1 = tuple(int(v) for v in eval(str(row["Cal_Index_1"])))
        pt2 = tuple(int(v) for v in eval(str(row["Cal_Index_2"])))
        pt1 = (pt1[0], pt1[1], 0) if len(pt1) == 2 else pt1
        pt2 = (pt2[0], pt2[1], 0) if len(pt2) == 2 else pt2
        real_distance_cm = float(row["Real_World_Distance_cm"])
        return pt1, pt2, real_distance_cm

    if {"Stage", "Pixel_X", "Pixel_Y"}.issubset(df.columns):
        cal_df = df[df["Stage"] == "Calibration"]
        if len(cal_df) >= 2:
            r1, r2 = cal_df.iloc[0], cal_df.iloc[1]
            pt1 = (int(r1["Pixel_X"]), int(r1["Pixel_Y"]), int(r1.get("Frame", 0)))
            pt2 = (int(r2["Pixel_X"]), int(r2["Pixel_Y"]), int(r2.get("Frame", 0)))
            if "Calibration_Ratio_cm_per_px" in df.columns:
                ratio = float(df.iloc[0]["Calibration_Ratio_cm_per_px"])
                real_distance_cm = ratio * math.hypot(pt2[0] - pt1[0], pt2[1] - pt1[1])
            else:
                real_distance_cm = simpledialog.askfloat(
                    "Calibration Scale", "Enter real-world distance in cm:", minvalue=0.001
                )
            if real_distance_cm and real_distance_cm > 0:
                return pt1, pt2, real_distance_cm
    return None


def save_calibration_csv(video_dir, muid, pt1, pt2, pixel_distance, real_distance_cm, cm_per_pixel):
    """Export two-row calibration CSV when new_calibration is True."""
    cal_index_1 = f"({int(pt1[0])}, {int(pt1[1])})"
    cal_index_2 = f"({int(pt2[0])}, {int(pt2[1])})"
    cal_rows = [
        {
            "MUID": str(muid),
            "Calibration_Ratio_cm_per_px": cm_per_pixel,
            "Cal_Index_1": cal_index_1,
            "Cal_Index_2": cal_index_2,
            "Pixel_Distance": pixel_distance,
            "Real_World_Distance_cm": real_distance_cm,
        },
        {
            "MUID": str(muid),
            "Calibration_Ratio_cm_per_px": cm_per_pixel,
            "Cal_Index_1": cal_index_1,
            "Cal_Index_2": cal_index_2,
            "Pixel_Distance": pixel_distance,
            "Real_World_Distance_cm": real_distance_cm,
        },
    ]
    pd.DataFrame(cal_rows).to_csv(os.path.join(video_dir, f"{muid}_calibration.csv"), index=False)

def main():
    global clicked_points, current_stage, frame_idx, pts_per_side, max_right_idx, max_left_idx, new_calibration

    # 1. Select Video File
    root = tk.Tk()
    root.withdraw()
    video_path = filedialog.askopenfilename(title="Select Video File for Manual Analysis")

    if not video_path:
        print("No file selected. Exiting.")
        return

    # Prompt user for the number of points per hind leg side (minimum 2 points required to calculate at least 1 stride)
    pts_input = simpledialog.askinteger("Configuration", "Enter number of points to click per hind paw:", initialvalue=3, minvalue=3)
    if pts_input is None:
        print("No point count entered. Exiting.")
        return
    
    pts_per_side = pts_input
    # Index boundaries dynamically defined based on user configuration:
    # Index 0, 1 -> Calibration
    # Index 2 to (2 + pts_per_side - 1) -> Hind Right
    # Index (2 + pts_per_side) to (2 + 2*pts_per_side - 1) -> Hind Left
    max_right_idx = 2 + pts_per_side
    max_left_idx = 2 + (2 * pts_per_side)

    # Generate the output file name based on the directory/folder that the video is in
    video_dir = os.path.dirname(video_path)
    folder_name = os.path.basename(video_dir)
    output_file = os.path.join(video_dir, f"{folder_name}_EasyGait_Parameter.csv")

    # Obtain the MUID of each video based on the video filename
    video_name = os.path.basename(video_path)
    muid = os.path.splitext(video_name)[0]

    # 2. Extract Native Video Properties
    cap = cv2.VideoCapture(video_path)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    fps = cap.get(cv2.CAP_PROP_FPS) #Get FPS, this is important for the Temporal Parameteres

    if fps <= 0 or math.isnan(fps):
        fps = 30.0

    # Read first frame for calibration
    ret, frame = cap.read()
    if not ret:
        print("Error reading video file.")
        cap.release()
        return

    #Resize the screeen so regardless of the size of the video, it can always be displayed on computer.
    # Get original height and width of the frame
    h, w = frame.shape[:2]
    # Set desired width and calculate proportional height
    display_w = 800
    frameConvertRatio = display_w / w
    display_h = int(frameConvertRatio* h)
    first_frame_resized = cv2.resize(frame, (display_w, display_h))

    # 3. Stage 1: Calibration (Points 1 & 2)
    window_title = f"EasyGait - {video_name}"
    cv2.namedWindow(window_title)
    cv2.setMouseCallback(window_title, mouse_callback)

    tkMessageBox.showinfo("Step 1: Calibration",
                          "Click TWO points to mark a known reference distance.\nPress ENTER to confirm.\nPress 'C' to clear last point.")

    isRightFinished = False
    isLeftFinished = False

    while True:
        img_copy = first_frame_resized.copy()

        # Click two points, each points will display Cal 1 or 2
        for i, pt in enumerate(clicked_points[:2]):
            cv2.circle(img_copy, (pt[0], pt[1]), 5, (0, 0, 255), -1)
            cv2.putText(img_copy, f"Cal {i + 1}", (pt[0] + 8, pt[1] + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 255), 1)

        # Once clicked two points, connect them
        if len(clicked_points) == 2:
            cv2.line(img_copy, (clicked_points[0][0], clicked_points[0][1]),
                     (clicked_points[1][0], clicked_points[1][1]), (0, 255, 0), 2)

        cv2.imshow(window_title, img_copy)
        key = cv2.waitKey(30) & 0xFF

        # Once two points are clicked and press enter, finish the Calibration settings
        if key == 13 and len(clicked_points) == 2:  # ENTER
            # Prompt user for real world distance of the drawn scale
            real_distance_cm = simpledialog.askfloat("Calibration Scale", "Enter real-world distance in cm:", minvalue=0.001)
            if real_distance_cm is None or real_distance_cm <= 0:
                    print("Invalid calibration. Exiting.")
                    cv2.destroyAllWindows()
                    cap.release()
                    return
            else:
                new_calibration = True
                break

        # If press the button C regardless of capitalization, it can undo the last point
        elif key == ord('c') or key == ord('C'):
            if len(clicked_points) > 0:
                clicked_points.pop()
                print("Last calibration point removed.")

        elif key == ord('l') or key == ord('L'):
            loaded = load_calibration_from_csv()
            if loaded is not None and len(loaded) == 3 and all(v is not None for v in loaded):
                pt1, pt2, real_distance_cm = loaded
                clicked_points = [pt1, pt2]
                new_calibration = False
                break
            else:
                tkMessageBox.showwarning(
                    "Invalid Calibration",
                    "No valid calibration set found. Please perform manual calibration."
                )

    # Calculate Pixel Distance between the two points.
    (cx1, cy1, _), (cx2, cy2, _) = clicked_points[0], clicked_points[1]
    pixel_distance = math.sqrt((cx2 - cx1) ** 2 + (cy2 - cy1) ** 2)

 

    # Calculate the convertion ratio between Pixel Distance and Real Distance. With this calibration
    # Any data generated in pixel distance can multiply this conversion ratio to output real world distance (cm).
    cm_per_pixel = (real_distance_cm / pixel_distance)
    print(f"Calibration Set: {cm_per_pixel:.5f} cm/pixel | Video Framerate: {fps:.2f} FPS")

    # 4. Interactive Gait Video Player Settings
    current_stage = "HIND_RIGHT"
    tkMessageBox.showinfo("Step 2: Track Path",
                          f"Use trackbar to navigate time.\nPress SPACEBAR to Pause/Play.\nClick {pts_per_side} consecutive Hind Right steps.\nPress 'C' to Undo last point.\nPress 'ENTER' when finished")

    frame_idx = 0
    is_playing = True
    playback_speed = 100
    cv2.createTrackbar("Timeline", window_title, 0, total_frames - 1, lambda val: None)

    # 5. Continuous Slow Motion Playback Loop
    while current_stage != "DONE":
        trackbar_pos = cv2.getTrackbarPos("Timeline", window_title)
        if not is_playing:
            frame_idx = trackbar_pos
        else:
            cv2.setTrackbarPos("Timeline", window_title, frame_idx)

        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
        ret, frame = cap.read()

        # Looping logic if end of video is reached
        if not ret:
            frame_idx = 0
            cv2.setTrackbarPos("Timeline", window_title, frame_idx)
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
            ret, frame = cap.read()
            if not ret:
                print("Error looping video file.")
                break

        frame_resized = cv2.resize(frame, (display_w, display_h))

        cv2.putText(frame_resized, f"Stage: Click {pts_per_side} {current_stage.replace('_', ' ')} Points", (15, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)
        cv2.putText(frame_resized, f"Frame: {frame_idx} / {total_frames - 1} | [Space]: Pause | [C]: Undo", (15, 55),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, (200, 200, 200), 1)

        # Dynamic Drawing for Hind Right Paws. Right paw clicks reside in indices [2 : max_right_idx]
        if len(clicked_points) >= 3:
            right_end_idx = min(len(clicked_points), max_right_idx)
            for j in range(2, right_end_idx):
                pt = clicked_points[j]
                cv2.circle(frame_resized, (pt[0], pt[1]), 6, (255, 191, 0), -1)
                cv2.putText(frame_resized, f"R{j - 1}", (pt[0] + 8, pt[1]), cv2.FONT_HERSHEY_SIMPLEX, 0.5,
                            (255, 191, 0), 2)
                # Connect consecutive points with a line
                if j > 2:
                    cv2.line(frame_resized, (clicked_points[j - 1][0], clicked_points[j - 1][1]),
                             (clicked_points[j][0], clicked_points[j][1]), (255, 191, 0), 2)

            
            if len(clicked_points) >= max_right_idx and not isRightFinished:
                isRightFinished = True
                tkMessageBox.showinfo(
                    "Finished Collecting Right Hind Leg",
                    f"Finished collecting {pts_per_side} Right Coordinates.\n\n"
                    "Click OK, then click back into the EasyGait window.\n"
                    "Press [ENTER] to begin marking the Left Hind Leg.\n"
                    "Press [C] to undo any points."
                )
            if len(clicked_points) < max_right_idx:
                isRightFinished = False

        # Dynamic Drawing for Hind Left Paws. Left paw clicks reside in indices [max_right_idx : max_left_idx]
        if len(clicked_points) >= max_right_idx + 1:
            cv2.putText(frame_resized, f"Frame: {frame_idx} / {total_frames - 1} | [Space]: Pause | [C]: Undo", (15, 55),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.4, (200, 200, 200), 1)

            left_end_idx = min(len(clicked_points), max_left_idx)
            for k in range(max_right_idx, left_end_idx):
                pt = clicked_points[k]
                cv2.circle(frame_resized, (pt[0], pt[1]), 6, (0, 69, 255), -1)
                cv2.putText(frame_resized, f"L{k - max_right_idx + 1}", (pt[0] + 8, pt[1]), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 69, 255),
                            2)
                # Connect consecutive points with a line
                if k > max_right_idx:
                    cv2.line(frame_resized, (clicked_points[k - 1][0], clicked_points[k - 1][1]),
                             (clicked_points[k][0], clicked_points[k][1]), (0, 69, 255), 2)

            if len(clicked_points) >= max_left_idx and not isLeftFinished:
                isLeftFinished = True
                tkMessageBox.showinfo(
                    "Finished Collecting Left Hind Leg",
                    f"Finished collecting {pts_per_side} Left Coordinates.\n\n"
                    "Click OK, then click back into the EasyGait window.\n"
                    "Press [ENTER] to complete gait analysis.\n"
                    "Press [C] to undo any points."
                )

            if len(clicked_points) < max_left_idx:
                isLeftFinished = False

        cv2.imshow(window_title, frame_resized)

        # User key functions. Space pause the video, enter just finish calculation, C undo the last point.
        key = cv2.waitKey(playback_speed if is_playing else 30) & 0xFF
        if key == 32:  # SPACEBAR
            is_playing = not is_playing
        elif key == 13:  # ENTER
            if current_stage == "HIND_RIGHT" and len(clicked_points) == max_right_idx:
                current_stage = "HIND_LEFT"
                tkMessageBox.showinfo("Step 3: Track Hind Left",
                                      f"Hind Right registered.\nNow click {pts_per_side} consecutive Hind Left steps.")
            elif current_stage == "HIND_LEFT" and len(clicked_points) == max_left_idx:
                current_stage = "DONE"
                tkMessageBox.showinfo("Step 4: Confirm Data", 
                                      "Hind Left registered. EasyGait Completes.")
            elif current_stage == "DONE":
                break
        elif key == ord('c') or key == ord('C'):  # Undo functionality
            if len(clicked_points) > 2:  # Do not delete calibration points here
                popped = clicked_points.pop()
                print(f"Removed last tracked point. Total points: {len(clicked_points)}")
                # Reset tracking stage if rolled back below right paw quota
                if len(clicked_points) < max_right_idx:
                    current_stage = "HIND_RIGHT"
        elif key == 27:  # ESC. End the program does not output anything.
            cv2.destroyAllWindows()
            cap.release()
            return

        if is_playing:
            frame_idx += 1
            if frame_idx >= total_frames:
                frame_idx = 0  # Force loop restart index initialization

    cv2.destroyAllWindows()
    cap.release()

    # 6. Complete Mathematical & Structural Row Output System
    if len(clicked_points) == max_left_idx:
        # Extract Right and Left paw tracking sequences dynamically
        right_pts = clicked_points[2 : max_right_idx]
        left_pts = clicked_points[max_right_idx : max_left_idx]

        # Stride Width Calculations (Simplified Y-Axis Only across paired points)
        cm_sw_list = []
        for idx in range(pts_per_side):
            px_sw = abs(left_pts[idx][1] - right_pts[idx][1])
            cm_sw_list.append(px_sw * cm_per_pixel)
        cm_sw_avg = sum(cm_sw_list) / len(cm_sw_list)

        # Dynamic calculation of Right Stride Lengths, Durations, and Velocities
        cm_r_list = []
        t_r_list = []
        sp_r_list = []
        for i in range(len(right_pts) - 1):
            p_start, p_end = right_pts[i], right_pts[i + 1]
            px_dist = math.hypot(p_end[0] - p_start[0], p_end[1] - p_start[1])
            cm_dist = px_dist * cm_per_pixel
            cm_r_list.append(cm_dist)

            t_duration = abs(p_end[2] - p_start[2]) / fps
            t_r_list.append(t_duration)

            speed = cm_dist / t_duration if t_duration > 0 else 0
            sp_r_list.append(speed)

        # Dynamic calculation of Left Stride Lengths, Durations, and Velocities
        cm_l_list = []
        t_l_list = []
        sp_l_list = []
        for i in range(len(left_pts) - 1):
            p_start, p_end = left_pts[i], left_pts[i + 1]
            px_dist = math.hypot(p_end[0] - p_start[0], p_end[1] - p_start[1])
            cm_dist = px_dist * cm_per_pixel
            cm_l_list.append(cm_dist)

            t_duration = abs(p_end[2] - p_start[2]) / fps
            t_l_list.append(t_duration)

            speed = cm_dist / t_duration if t_duration > 0 else 0
            sp_l_list.append(speed)

        # Calculate Spatial Means for right, left, and overall average stride length
        cm_r_avg = sum(cm_r_list) / len(cm_r_list) if cm_r_list else 0
        cm_l_avg = sum(cm_l_list) / len(cm_l_list) if cm_l_list else 0
        all_cm_strides = cm_r_list + cm_l_list
        cm_overall_avg = sum(all_cm_strides) / len(all_cm_strides) if all_cm_strides else 0

        # Calculate Temporal Means for stride duration and speed
        all_t_durations = t_r_list + t_l_list
        t_overall_avg = sum(all_t_durations) / len(all_t_durations) if all_t_durations else 0

        all_speeds = sp_r_list + sp_l_list
        sp_overall_avg = sum(all_speeds) / len(all_speeds) if all_speeds else 0

        # Formulate metrics row array using video filename as MUID
        new_row = {
            'MUID': [str(muid)],
            'Average Stride Width (cm)': [cm_sw_avg],
            'Average Stride Length (cm)': [cm_overall_avg],
            'Right Avg Stride (cm)': [cm_r_avg],
            'Left Avg Stride (cm)': [cm_l_avg],
            'AvgStride Duration (second)': [t_overall_avg],
            'Avg Stride Speed (cm / second)': [sp_overall_avg]
        }
        new_df = pd.DataFrame(new_row)

        # File Handling Logic: Check file existence, verify MUID status, rewrite or append
        if os.path.exists(output_file):
            try:
                existing_df = pd.read_csv(output_file)
                # Drop existing row matching MUID if present to enable a safe rewrite sequence
                if 'MUID' in existing_df.columns:
                    existing_df = existing_df[existing_df['MUID'].astype(str) != str(muid)]

                final_df = pd.concat([existing_df, new_df], ignore_index=True)
            except Exception as e:
                print(f"Error checking file, fallback to initialization pattern: {e}")
                final_df = new_df
        else:
            final_df = new_df

        # Save to localized disk location
        final_df.to_csv(output_file, index=False)
        print(f"\nAnalysis Saved Successfully to: {output_file}")
        
        save_coordinates_and_trajectory_snapshot(video_dir, muid, first_frame_resized, clicked_points, cm_per_pixel, pts_per_side, max_right_idx, max_left_idx)
        
        # Inside export block:
        if new_calibration:
            save_calibration_csv(video_dir, muid, clicked_points[0], clicked_points[1], pixel_distance, real_distance_cm, cm_per_pixel)

        tkMessageBox.showinfo("Success", f"Metrics updated for MUID (Video): {muid}\nFile Location: {output_file}")


def save_coordinates_and_trajectory_snapshot(video_dir, muid, base_frame, clicked_points, cm_per_pixel, pts_per_side, max_right_idx, max_left_idx):
    # 1. Output CSV with all click points and coordinates
    rows = []
    
    # Calibration
    for i, pt in enumerate(clicked_points[:2]):
        rows.append({
            'MUID': muid,
            'Stage': 'Calibration',
            'Point_Label': f'Cal_{i + 1}',
            'Frame': pt[2],
            'Pixel_X': pt[0],
            'Pixel_Y': pt[1],
            'Calibrated_X_cm': pt[0] * cm_per_pixel,
            'Calibrated_Y_cm': pt[1] * cm_per_pixel
        })
        
    # Hind Right (Blue)
    right_pts = clicked_points[2:max_right_idx]
    for i, pt in enumerate(right_pts):
        rows.append({
            'MUID': muid,
            'Stage': 'Hind_Right',
            'Point_Label': f'R{i + 1}',
            'Frame': pt[2],
            'Pixel_X': pt[0],
            'Pixel_Y': pt[1],
            'Calibrated_X_cm': pt[0] * cm_per_pixel,
            'Calibrated_Y_cm': pt[1] * cm_per_pixel
        })
        
    # Hind Left (Red)
    left_pts = clicked_points[max_right_idx:max_left_idx]
    for i, pt in enumerate(left_pts):
        rows.append({
            'MUID': muid,
            'Stage': 'Hind_Left',
            'Point_Label': f'L{i + 1}',
            'Frame': pt[2],
            'Pixel_X': pt[0],
            'Pixel_Y': pt[1],
            'Calibrated_X_cm': pt[0] * cm_per_pixel,
            'Calibrated_Y_cm': pt[1] * cm_per_pixel
        })

    csv_path = os.path.join(video_dir, f"{muid}_coordinates.csv")
    pd.DataFrame(rows).to_csv(csv_path, index=False)
    print(f"Coordinates CSV saved to: {csv_path}")

    # 2. Output JPG of first frame with plotted coordinates
    img_out = base_frame.copy()

    # Draw Calibration Points and Line (Green line)
    if len(clicked_points) >= 2:
        cv2.circle(img_out, (clicked_points[0][0], clicked_points[0][1]), 5, (0, 0, 255), -1)
        cv2.putText(img_out, "Cal 1", (clicked_points[0][0] + 8, clicked_points[0][1] + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 255), 1)
        cv2.circle(img_out, (clicked_points[1][0], clicked_points[1][1]), 5, (0, 0, 255), -1)
        cv2.putText(img_out, "Cal 2", (clicked_points[1][0] + 8, clicked_points[1][1] + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (0, 0, 255), 1)
        cv2.line(img_out, (clicked_points[0][0], clicked_points[0][1]), (clicked_points[1][0], clicked_points[1][1]), (0, 255, 0), 2)

    # Draw Right Paw Trajectory (Blue: (255, 0, 0))
    for j in range(len(right_pts)):
        pt = right_pts[j]
        cv2.circle(img_out, (pt[0], pt[1]), 6, (255, 0, 0), -1)
        cv2.putText(img_out, f"R{j + 1}", (pt[0] + 8, pt[1]), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 0, 0), 2)
        if j > 0:
            cv2.line(img_out, (right_pts[j - 1][0], right_pts[j - 1][1]), (pt[0], pt[1]), (255, 0, 0), 2)

    # Draw Left Paw Trajectory (Red: (0, 0, 255))
    for k in range(len(left_pts)):
        pt = left_pts[k]
        cv2.circle(img_out, (pt[0], pt[1]), 6, (0, 0, 255), -1)
        cv2.putText(img_out, f"L{k + 1}", (pt[0] + 8, pt[1]), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2)
        if k > 0:
            cv2.line(img_out, (left_pts[k - 1][0], left_pts[k - 1][1]), (pt[0], pt[1]), (0, 0, 255), 2)

    jpg_path = os.path.join(video_dir, f"{muid}_trajectory.jpg")
    cv2.imwrite(jpg_path, img_out)
    print(f"Plotted trajectory snapshot saved to: {jpg_path}")


if __name__ == '__main__':
    main()