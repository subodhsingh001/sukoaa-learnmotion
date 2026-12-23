import Staff from '../../../staff-manager';
export default async function Screen({params}:{params:Promise<{kind:string;record:string}>}){const p=await params;return <Staff {...p}/>}
