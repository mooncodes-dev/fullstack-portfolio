import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "와이너리 여행 일지 사이트",
  description: "와이너리 투어와 와인 시음 후기를 공유하고, 와이너리 사진을 파일로 업로드할 수 있다. 방문자가 일지에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
