import { NextResponse } from "next/server";
import { fetchAllSectors } from "@/lib/market/yahoo";

export const dynamic = "force-dynamic";

export async function GET(){
    const sectors = await fetchAllSectors();
    const okCount = sectors.filter((s)=>!s.error).length;

    const ranked = [...sectors].sort((a,b)=>{
        const aAnomaly = a.anomaly?.isAnomaly ? 1 : 0;
        const bAnomaly = b.anomaly?.isAnomaly ? 1 : 0;
        if (aAnomaly !== bAnomaly) return bAnomaly - aAnomaly;

        const az = Math.abs(a.anomaly?.zScore ?? 0);
        const bz = Math.abs(b.anomaly?.zScore ?? 0);
        return bz-az;
    });

    const anomalies = ranked.filter((s)=>s.anomaly?.isAnomaly)
        .map((s)=>({
            symbol:s.symbol,
            name:s.name,
            zScore:s.anomaly!.zScore,
            changePercent:s.changePercent,
        }));

    return NextResponse.json(
        {
            updatedAt: new Date().toISOString(), 
            okCount, 
            anomalies, 
            sectors: ranked.map((s) => ({
                symbol: s.symbol,
                name: s.name,
                price: s.price,
                changePercent: s.changePercent,
                weekAgoClose: s.weekAgoClose,
                weeklyChangePercent: s.weeklyChangePercent,
                asOf: s.asOf,
                anomaly: s.anomaly,
                error: s.error,
            })),
        },
        {status:okCount === 0 ? 502 : 200}
    )
}