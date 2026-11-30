import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "울진 금강송 숲 여행 페이지",
  description: "울진 금강송 숲길과 산림 체험을 기록하고, 숲 사진을 파일로 업로드할 수 있다. 방문자가 기록에 댓글을 남길 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
