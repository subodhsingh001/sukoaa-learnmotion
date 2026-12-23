import Staff from "@/app/school-admin/structure/staff-manager";
export default async function Page({params}:{params:Promise<{record:string}>}){const {record}=await params;return <Staff kind="teachers" record={record}/>;}
