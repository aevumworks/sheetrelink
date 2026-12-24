"""Experimental title metadata extraction for the tested FHWA landscape template only."""
import re
import subprocess
import xml.etree.ElementTree as ET
import argparse
import csv
import sys

def words_in(page, box):
    w,h = float(page.attrib['width']),float(page.attrib['height'])
    rows=[]
    for line in page.findall('.//{*}line'):
        words=[]
        for word in line.findall('{*}word'):
            a=word.attrib
            cx=(float(a['xMin'])+float(a['xMax']))/(2*w)
            cy=(float(a['yMin'])+float(a['yMax']))/(2*h)
            if box[0]<=cx<=box[2] and box[1]<=cy<=box[3]:
                words.append((cx,cy,word.text or ''))
        if words:
            rows.append((sum(y for x,y,t in words)/len(words),' '.join(t for x,y,t in sorted(words))))
    return ' '.join(t for y,t in sorted(rows)).upper()

def extract(path):
    xml=subprocess.run(['pdftotext','-bbox-layout',str(path),'-'],check=True,capture_output=True).stdout
    out={}
    for i,p in enumerate(ET.fromstring(xml).findall('.//{*}page'),1):
        # Explicit FHWA landscape template, not auto-detected or universal.
        if float(p.attrib['width']) <= float(p.attrib['height']): continue
        sid=words_in(p,(.90,.895,.96,.915))
        title=words_in(p,(.72,.922,.90,.965))
        m=re.fullmatch(r'(M *)?\d+-\d+',sid)
        if m and title:
            out[i]=(title, 'metric' if m.group(1) else 'customary')
    return out

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdf")
    args = parser.parse_args()
    data = extract(args.pdf)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["page", "title", "units"])
    writer.writerows((page, *label) for page, label in data.items())
