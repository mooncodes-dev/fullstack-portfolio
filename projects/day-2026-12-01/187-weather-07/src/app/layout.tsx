import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "건설 현장 날씨 사이트",
  description: "건설 현장별 날씨와 작업 적정 정보를 제공하고, 현장 사진을 파일로 업로드할 수 있다. 방문자가 날씨 기록에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
