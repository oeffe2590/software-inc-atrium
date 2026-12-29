using System;
using System.Collections;
using System.Collections.Generic;
using System.IO;
using System.Reflection;

public static class ObjCheck
{
    public static string Run()
    {
        string root = Environment.GetEnvironmentVariable("PACK");
        Type importer = typeof(Room).Assembly.GetType("ObjImporter", true);
        MethodInfo load = importer.GetMethod("ImportGeometry",
            BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.Static);
        int maximum = 0, files = 0;
        long vertices = 0, triangles = 0;
        foreach (string file in Directory.GetFiles(root, "*.obj"))
        {
            var objects = (List<Hashtable>)load.Invoke(null, new object[] { File.ReadAllText(file), true, true });
            if (objects.Count != 1) return "Unexpected object count in " + file;
            Hashtable model = objects[0];
            int count = ((ICollection)model["vertices"]).Count;
            if (count < 3 || count > 65535 || count != ((ICollection)model["normals"]).Count ||
                count != ((ICollection)model["uvs"]).Count)
                return "Invalid vertex data in " + file;
            var meshes = (IList)model["subMeshes"];
            if (meshes.Count == 0) return "No mesh in " + file;
            foreach (Hashtable mesh in meshes)
            {
                var indices = (IList)mesh["triangles"];
                if (indices.Count % 3 != 0 || indices.Count < 3) return "Invalid mesh in " + file;
                triangles += indices.Count / 3;
            }
            maximum = Math.Max(maximum, count);
            vertices += count;
            files++;
        }
        return files + " files, " + vertices + " vertices, " + triangles + " triangles, max " + maximum;
    }
}
