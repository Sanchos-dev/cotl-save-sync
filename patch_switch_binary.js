const fs = require('fs');
const path = require('path');
const zlib = require('zlib');
const msgpack = require('@msgpack/msgpack');
const lz4 = require('@addmaple/lz4/inline');
const crypto = require('crypto');
const AdmZip = require('adm-zip');

// Portable Paths based on script directory
const CULT_SYNC_DIR = __dirname;
const TEMP_DIR = path.join(CULT_SYNC_DIR, "temp_extracted");

// Cult of the Lamb PC 1.5.26.1060 / Switch 1.5.27-1.5.29
const PC_VERSION = "1.5.26.1060";
const SWITCH_VERSION = "1.5.29";
const SWITCH_SLOT_LENGTH = 1395;
const PC_SLOT_LENGTH = 1397;

let PC_SAVES_DIR;
if (process.env.CULT_PC_SAVE_DIR) {
    PC_SAVES_DIR = process.env.CULT_PC_SAVE_DIR;
} else if (process.platform === 'win32') {
    PC_SAVES_DIR = path.join(process.env.USERPROFILE, 'AppData', 'LocalLow', 'Massive Monster', 'Cult Of The Lamb', 'saves');
} else {
    const homeDir = process.env.HOME || `/home/${process.env.USER}`;
    const protonPath = path.join(homeDir, '.local', 'share', 'Steam', 'steamapps', 'compatdata', '1313140', 'pfx', 'drive_c', 'users', 'steamuser', 'AppData', 'LocalLow', 'Massive Monster', 'Cult Of The Lamb', 'saves');
    const nativePath = path.join(homeDir, '.config', 'unity3d', 'Massive Monster', 'Cult Of The Lamb', 'saves');
    if (fs.existsSync(protonPath)) {
        PC_SAVES_DIR = protonPath;
    } else if (fs.existsSync(nativePath)) {
        PC_SAVES_DIR = nativePath;
    } else {
        PC_SAVES_DIR = protonPath;
    }
}

// Helper to decrypt AES-128-CBC save file
function decryptSave(filePath) {
    const data = fs.readFileSync(filePath);
    if (data[0] !== 0x45) throw new Error("File is not encrypted with 'E' prefix!");
    const key = data.slice(1, 17);
    const iv = data.slice(17, 33);
    const ciphertext = data.slice(33);
    
    const decipher = crypto.createDecipheriv('aes-128-cbc', key, iv);
    decipher.setAutoPadding(false);
    let decrypted = Buffer.concat([decipher.update(ciphertext), decipher.final()]);
    
    // PKCS7 unpadding
    const padLen = decrypted[decrypted.length - 1];
    if (padLen > 0 && padLen <= 16) {
        decrypted = decrypted.slice(0, -padLen);
    }
    return decrypted;
}

// Helper to decompress and decode Switch save or metadata
async function decodeCompressedMP(buffer) {
    if (buffer.slice(0, 2).toString() === "MP") {
        buffer = buffer.slice(2);
    }
    
    // Decode outer MessagePack (array of blocks)
    const outer = msgpack.decode(buffer);
    if (Array.isArray(outer) && outer[0] && outer[0].type === 98) {
        const compressedHeader = outer[0];
        const headerGenerator = msgpack.decodeMulti(compressedHeader.data);
        const header = Array.from(headerGenerator);
        
        const compressedBody = outer.slice(1);
        const decompressedBody = [];
        for (let i = 0; i < compressedBody.length; i++) {
            const decompressed = await lz4.decompressBlock(compressedBody[i], header[i]);
            decompressedBody.push(decompressed);
        }
        
        const totalLength = decompressedBody.reduce((acc, curr) => acc + curr.length, 0);
        const combined = new Uint8Array(totalLength);
        let offset = 0;
        for (const block of decompressedBody) {
            combined.set(block, offset);
            offset += block.length;
        }
        
        return msgpack.decode(combined);
    } else {
        return outer;
    }
}

// Compress a flat array to the block compressed format
async function encodeCompressedMP(flatArray) {
    const encodedFlat = msgpack.encode(flatArray);
    
    // Chunk into 32KB blocks
    const blockSize = 32768;
    const blocks = [];
    const lengths = [];
    for (let o = 0; o < encodedFlat.length; o += blockSize) {
        const chunk = encodedFlat.slice(o, o + blockSize);
        blocks.push(chunk);
        lengths.push(chunk.length);
    }
    
    // Compress blocks using lz4
    const compressedBlocks = [];
    for (let i = 0; i < blocks.length; i++) {
        const compressed = await lz4.compressBlock(blocks[i]);
        compressedBlocks.push(compressed);
    }
    
    // Construct header
    const headerBytes = Buffer.concat(lengths.map(len => msgpack.encode(len)));
    const newHeader = new msgpack.ExtData(98, headerBytes);
    
    // Assemble outer array and encode
    const outerArray = [newHeader, ...compressedBlocks];
    return msgpack.encode(outerArray);
}

// Decode Switch-side gzip'd JSON (files start with "ZB" followed by gzip data)
function decodeSwitchCompressedJson(buffer) {
    let gz = buffer;
    if (gz.slice(0, 2).toString() === "ZB") {
        gz = gz.slice(2);
    }
    const jsonBuffer = zlib.gunzipSync(gz);
    const text = jsonBuffer.toString('utf8').replace(/^\uFEFF/, '');
    return JSON.parse(text);
}

// Encode JSON in Switch format: "ZB" + gzip(UTF-8 BOM + JSON)
function encodeSwitchCompressedJson(obj) {
    const bom = Buffer.from([0xEF, 0xBB, 0xBF]);
    const json = Buffer.from(JSON.stringify(obj), 'utf8');
    const gz = zlib.gzipSync(Buffer.concat([bom, json]));
    return Buffer.concat([Buffer.from('ZB'), gz]);
}

function stripBom(text) {
    return text.replace(/^\uFEFF/, '');
}

// Switch -> PC Sync Logic
async function runSwitchToPc() {
    console.log("=== RUNNING SWITCH -> PC CONVERSION ===");
    
    const files = fs.readdirSync(TEMP_DIR);
    const slots = [];
    for (const file of files) {
        if (file.match(/^slot_\d+MP$/)) {
            slots.push({ switchFile: file, isSlot: true });
        } else if (file.match(/^meta_\d+MP$/)) {
            slots.push({ switchFile: file, isSlot: false });
        }
    }
    
    for (const fileObj of slots) {
        const switchPath = path.join(TEMP_DIR, fileObj.switchFile);
        if (!fs.existsSync(switchPath)) {
            console.log(`[Warning] Switch file ${fileObj.switchFile} not found in temp_extracted.`);
            continue;
        }
        
        console.log(`Processing ${fileObj.switchFile}...`);
        try {
            const buffer = fs.readFileSync(switchPath);
            const flatArray = await decodeCompressedMP(buffer);
            
            let finalBytes;
            if (fileObj.isSlot) {
                // Patch TwitchSettings to PC array
                flatArray[325] = [null, true, 20, true, true, true];
                flatArray[322] = [];
                flatArray[324] = false;
                flatArray[328] = [];
                flatArray[329] = [];
                
                // PC 1.5.26 (save format 1.5.27) appends two extra elements:
                // nested array (DLC/unlocked items, empty is filled by the game) and 0.
                while (flatArray.length < PC_SLOT_LENGTH) {
                    if (flatArray.length === PC_SLOT_LENGTH - 2) {
                        flatArray.push([]);
                    } else if (flatArray.length === PC_SLOT_LENGTH - 1) {
                        flatArray.push(0);
                    } else {
                        flatArray.push([]);
                    }
                }
                if (flatArray.length > PC_SLOT_LENGTH) {
                    flatArray.length = PC_SLOT_LENGTH;
                }
                console.log(`  Patched slot array size: ${flatArray.length}`);
                
                // slots MUST be compressed on PC
                finalBytes = await encodeCompressedMP(flatArray);
            } else {
                // Patch metadata version
                const flatMeta = flatArray;
                flatMeta[29] = PC_VERSION;
                console.log(`  Updated metadata version to ${PC_VERSION}`);
                // metadata MUST be uncompressed flat MessagePack on PC
                finalBytes = msgpack.encode(flatMeta);
            }
            
            const outPath = path.join(CULT_SYNC_DIR, fileObj.switchFile + "_patched.bin");
            fs.writeFileSync(outPath, finalBytes);
            console.log(`  Saved patched binary to ${outPath} (${finalBytes.length} bytes)`);
            
        } catch (e) {
            console.error(`  Error processing ${fileObj.switchFile}:`, e);
        }
    }

    // Convert Switch persistence (ZB + gzip JSON) to PC persistence.json (plain JSON, encrypted later)
    const persistencePath = path.join(TEMP_DIR, "persistence");
    if (fs.existsSync(persistencePath)) {
        console.log("Processing persistence...");
        try {
            const data = decodeSwitchCompressedJson(fs.readFileSync(persistencePath));
            // PC-only fields (absent on Switch) with their defaults
            if (!("PhotoModePictureIndex" in data)) data.PhotoModePictureIndex = 0;
            if (!("RevealedBonusComic" in data)) data.RevealedBonusComic = false;
            if (!("OpenedBonusComic" in data)) data.OpenedBonusComic = false;
            const outPath = path.join(CULT_SYNC_DIR, "persistence.json_patched.bin");
            fs.writeFileSync(outPath, Buffer.from(JSON.stringify(data), 'utf8'));
            console.log(`  Saved patched persistence to ${outPath}`);
        } catch (e) {
            console.error("  Error processing persistence:", e);
        }
    }
}

// PC -> Switch Sync Logic
async function runPcToSwitch() {
    console.log("=== RUNNING PC -> SWITCH CONVERSION ===");
    
    // Find a local Switch backup zip to use as the base (must contain slot_NMP files)
    const files = fs.readdirSync(CULT_SYNC_DIR);
    const explicitBase = process.argv[3] ? path.resolve(process.argv[3]) : null;

    let baseZipPath;
    if (explicitBase) {
        if (!fs.existsSync(explicitBase)) {
            throw new Error(`Base Switch backup not found: ${explicitBase}`);
        }
        baseZipPath = explicitBase;
    } else {
        const zips = files.filter(f => f.toLowerCase().endsWith(".zip"));
        const candidates = zips
            .map(f => path.join(CULT_SYNC_DIR, f))
            .filter(zipPath => {
                try {
                    const entries = new AdmZip(zipPath).getEntries();
                    return entries.some(e => /(^|\/)slot_\d+MP$/.test(e.entryName));
                } catch (e) {
                    return false;
                }
            });
        if (candidates.length === 0) {
            throw new Error("No local Switch JKSV backup (.zip with slot_NMP files) found in the app folder! Select/import a local Switch save first, or place the original JKSV zip next to this script.");
        }
        candidates.sort((a, b) => fs.statSync(b).mtimeMs - fs.statSync(a).mtimeMs);
        baseZipPath = candidates[0];
    }

    const latestSwitchZip = path.basename(baseZipPath);
    console.log(`Using original Switch backup zip as base: ${latestSwitchZip}`);
    
    // Create copy of the base zip with the new sync name
    const now = new Date();
    const pad = (n) => String(n).padStart(2, '0');
    const timestamp = `${now.getFullYear()}-${pad(now.getMonth() + 1)}-${pad(now.getDate())}_${pad(now.getHours())}-${pad(now.getMinutes())}-${pad(now.getSeconds())}`;
    const profileName = (process.env.CULT_PROFILE_NAME || "sanchos").trim().replace(/[\\/:*?"<>|]/g, "_") || "sanchos";
    const zipFileName = `${profileName} - ${timestamp}.zip`;
    const targetZipPath = path.join(CULT_SYNC_DIR, zipFileName);
    
    fs.copyFileSync(baseZipPath, targetZipPath);
    console.log(`Created target ZIP copy: ${zipFileName}`);
    
    // Open the target zip
    const zip = new AdmZip(targetZipPath);

    // Some JKSV backups keep the files inside a subfolder; preserve that prefix
    const baseSlotEntry = zip.getEntries().find(e => /(^|\/)slot_\d+MP$/.test(e.entryName));
    const zipPrefix = baseSlotEntry
        ? baseSlotEntry.entryName.replace(/slot_\d+MP$/, '')
        : '';
    if (zipPrefix) console.log(`Using entry prefix inside ZIP: ${zipPrefix}`);

    // Detect the Switch version/format from the base backup's metadata.
    // Switch <= 1.5.27 uses 1395-element slots and compressed metadata.
    // Switch >= 1.5.28 uses 1397-element slots (same tail as PC) and plain metadata.
    let targetSwitchVersion = SWITCH_VERSION;
    let targetSwitchSlotLength = SWITCH_SLOT_LENGTH;
    let targetMetaCompressed = true;
    const baseMetaEntry = zip.getEntries().find(e => /(^|\/)meta_\d+MP$/.test(e.entryName));
    if (baseMetaEntry) {
        try {
            const rawMeta = baseMetaEntry.getData();
            let metaBuffer = rawMeta;
            if (metaBuffer.slice(0, 2).toString() === "MP") metaBuffer = metaBuffer.slice(2);
            const outerMeta = msgpack.decode(metaBuffer);
            targetMetaCompressed = Array.isArray(outerMeta) && outerMeta[0] && outerMeta[0].type === 98;
            const metaValue = targetMetaCompressed ? await decodeCompressedMP(rawMeta) : outerMeta;
            if (metaValue && typeof metaValue[29] === 'string') {
                targetSwitchVersion = metaValue[29];
            }
            const verParts = targetSwitchVersion.split('.').map(Number);
            const isNewSwitchFormat = (verParts[0] > 1) ||
                (verParts[0] === 1 && verParts[1] > 5) ||
                (verParts[0] === 1 && verParts[1] === 5 && verParts[2] >= 28);
            targetSwitchSlotLength = isNewSwitchFormat ? PC_SLOT_LENGTH : SWITCH_SLOT_LENGTH;
        } catch (e) {
            console.log(`[Warning] Could not inspect base meta (${e.message}); using defaults.`);
        }
    }
    console.log(`Target Switch version: ${targetSwitchVersion}, slot length: ${targetSwitchSlotLength}, compressed meta: ${targetMetaCompressed}`);
    
    const pcFiles = fs.existsSync(PC_SAVES_DIR) ? fs.readdirSync(PC_SAVES_DIR) : [];
    const slots = [];
    for (const file of pcFiles) {
        const slotMatch = file.match(/^slot_(\d+)\.mp$/);
        const metaMatch = file.match(/^meta_(\d+)\.mp$/);
        if (slotMatch) {
            slots.push({ pcFile: file, switchName: `slot_${slotMatch[1]}MP`, isSlot: true });
        } else if (metaMatch) {
            slots.push({ pcFile: file, switchName: `meta_${metaMatch[1]}MP`, isSlot: false });
        }
    }
    
    let filesProcessedCount = 0;
    
    for (const fileObj of slots) {
        const pcFilePath = path.join(PC_SAVES_DIR, fileObj.pcFile);
        if (!fs.existsSync(pcFilePath)) {
            console.log(`[Warning] PC file ${fileObj.pcFile} not found in saves folder.`);
            continue;
        }
        
        console.log(`Processing ${fileObj.pcFile}...`);
        try {
            // 1. Decrypt PC Save File
            const decrypted = decryptSave(pcFilePath);
            
            // 2. Decode to Flat Array
            const flatArray = await decodeCompressedMP(decrypted);
            
            let finalBytes;
            if (fileObj.isSlot) {
                // Patch TwitchSettings to null
                flatArray[325] = null;
                flatArray[322] = [];
                flatArray[324] = false;
                flatArray[328] = [];
                flatArray[329] = [];
                
                // Match the target Switch slot length:
                // <= 1.5.27 -> 1395, >= 1.5.28 -> 1397 (PC tail preserved).
                while (flatArray.length > targetSwitchSlotLength) {
                    flatArray.pop();
                }
                while (flatArray.length < targetSwitchSlotLength) {
                    if (targetSwitchSlotLength === PC_SLOT_LENGTH && flatArray.length === PC_SLOT_LENGTH - 2) {
                        flatArray.push([]);
                    } else if (targetSwitchSlotLength === PC_SLOT_LENGTH && flatArray.length === PC_SLOT_LENGTH - 1) {
                        flatArray.push(0);
                    } else {
                        flatArray.push([]);
                    }
                }
                console.log(`  Patched slot array size: ${flatArray.length}`);
                
                // Re-compress using LZ4
                const compressedBytes = await encodeCompressedMP(flatArray);
                
                // Prepend platform-specific Switch header "MP"
                finalBytes = Buffer.concat([Buffer.from('MP'), compressedBytes]);
            } else {
                // Patch metadata version
                const flatMeta = flatArray;
                flatMeta[29] = targetSwitchVersion;
                console.log(`  Updated metadata version to ${targetSwitchVersion}`);
                
                let metaBytes;
                if (targetMetaCompressed) {
                    // Older Switch saves use LZ4-compressed metadata
                    metaBytes = await encodeCompressedMP(flatMeta);
                } else {
                    // Switch 1.5.28+ stores metadata as plain MessagePack
                    metaBytes = msgpack.encode(flatMeta);
                }
                
                // Prepend platform-specific Switch header "MP"
                finalBytes = Buffer.concat([Buffer.from('MP'), metaBytes]);
            }
            
            // Overwrite file inside the copy ZIP
            const zipEntryName = zipPrefix + fileObj.switchName;
            try {
                zip.deleteFile(zipEntryName);
            } catch (err) {}
            zip.addFile(zipEntryName, finalBytes);
            console.log(`  Updated Switch-compatible binary in ZIP: ${zipEntryName} (${finalBytes.length} bytes)`);
            filesProcessedCount++;
            
        } catch (e) {
            console.error(`  Error processing ${fileObj.pcFile}:`, e);
        }
    }
    
    // Process PC persistence.json -> Switch persistence (ZB + gzip JSON)
    const pcPersistencePath = path.join(PC_SAVES_DIR, "persistence.json");
    if (fs.existsSync(pcPersistencePath)) {
        console.log("Processing persistence...");
        try {
            const decryptedPersistence = decryptSave(pcPersistencePath);
            const data = JSON.parse(stripBom(decryptedPersistence.toString('utf8')));
            // These fields exist only in the PC persistence schema
            delete data.PhotoModePictureIndex;
            delete data.RevealedBonusComic;
            delete data.OpenedBonusComic;
            const switchPersistence = encodeSwitchCompressedJson(data);
            const persistenceEntryName = zipPrefix + "persistence";
            try {
                zip.deleteFile(persistenceEntryName);
            } catch (err) {}
            zip.addFile(persistenceEntryName, switchPersistence);
            console.log(`  Updated Switch-compatible persistence in ZIP (${switchPersistence.length} bytes)`);
            filesProcessedCount++;
        } catch (e) {
            console.error("  Error processing persistence:", e);
        }
    }
    
    if (filesProcessedCount > 0) {
        // Write the updated ZIP
        zip.writeZip(targetZipPath);
        console.log(`\n[Success] Created Switch JKSV Backup: ${zipFileName}`);
        console.log(`ZIP_PATH:${targetZipPath}`);
    } else {
        fs.unlinkSync(targetZipPath);
        console.log("\n[Error] No PC files were processed, ZIP copy deleted.");
    }
}

async function main() {
    const mode = process.argv[2] || "s2p";
    if (mode === "p2s") {
        await runPcToSwitch();
    } else {
        await runSwitchToPc();
    }
}

main();
